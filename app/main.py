"""FastAPI application — Old Books Pipeline web service."""

import asyncio
import logging
import os
import shutil
import time
import uuid

from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from app.config import Quality, QUALITY_INFO, settings
from app.models import JobState, JobStatus
from app.pipeline import is_busy, run_pipeline, validate_api_keys, request_cancel

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(title="Old Books Pipeline", version="1.0.0")

JOB_MAX_AGE_HOURS = 24


async def cleanup_old_jobs():
    """Delete DONE jobs older than JOB_MAX_AGE_HOURS.

    ERROR and CANCELLED jobs are preserved indefinitely so that paid OCR results
    can be reused for resume (pipeline skips pages where format2/page_NNNN.txt
    already exists). Operator must prune them manually when no longer needed.
    """
    while True:
        await asyncio.sleep(3600)  # check every hour
        try:
            if not os.path.exists(settings.jobs_dir):
                continue
            now = time.time()
            cutoff = now - JOB_MAX_AGE_HOURS * 3600
            for job_id in os.listdir(settings.jobs_dir):
                job_dir = os.path.join(settings.jobs_dir, job_id)
                if not os.path.isdir(job_dir):
                    continue
                job = JobState.load(settings.jobs_dir, job_id)
                if not job:
                    continue
                if job.status == JobStatus.DONE and job.created_at < cutoff:
                    shutil.rmtree(job_dir, ignore_errors=True)
                    logger.info(f"Cleaned up old DONE job {job_id}")
        except Exception as e:
            logger.error(f"Cleanup error: {e}")


@app.on_event("startup")
async def startup():
    validate_api_keys()
    asyncio.create_task(cleanup_old_jobs())


@app.post("/api/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    quality: str = Form(default="standard"),
    title: str = Form(default=""),
):
    """Upload a PDF and start processing."""
    # Validate quality
    try:
        q = Quality(quality)
    except ValueError:
        raise HTTPException(400, f"Invalid quality: {quality}. Use: maximum, standard, economy")

    # One job at a time
    if is_busy():
        raise HTTPException(429, "Server is busy processing another job. Try again later.")

    # Validate file
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are accepted")

    # Create job
    job_id = uuid.uuid4().hex[:12]
    job_dir = os.path.join(settings.jobs_dir, job_id)
    os.makedirs(job_dir, exist_ok=True)

    # Save uploaded PDF (chunked to avoid loading entire file into memory)
    pdf_path = os.path.join(job_dir, "input.pdf")
    with open(pdf_path, "wb") as f:
        while chunk := await file.read(8 * 1024 * 1024):  # 8 MB chunks
            f.write(chunk)

    # Initialize job state
    book_title = title or os.path.splitext(file.filename)[0]
    job = JobState(
        job_id=job_id,
        quality=q.value,
        title=book_title,
    )
    job.save(settings.jobs_dir)

    # Start pipeline in background
    asyncio.create_task(run_pipeline(job))

    logger.info(f"Job {job_id} created: quality={q.value}, title={book_title}")

    return {
        "job_id": job_id,
        "status": "queued",
        "quality": q.value,
        "title": book_title,
    }


@app.post("/api/retry/{job_id}")
async def retry_job(job_id: str):
    """Retry a failed/stopped job. Resumes from where it left off."""
    if is_busy():
        raise HTTPException(429, "Server is busy processing another job.")

    job = JobState.load(settings.jobs_dir, job_id)
    if not job:
        raise HTTPException(404, "Job not found")

    # Reset state for retry
    job.status = JobStatus.QUEUED
    job.error = ""
    job.step = "Retrying..."
    job.save(settings.jobs_dir)

    asyncio.create_task(run_pipeline(job))
    logger.info(f"Job {job_id} retried")

    return {"job_id": job_id, "status": "queued"}


@app.post("/api/cancel/{job_id}")
async def cancel_job(job_id: str):
    """Cancel a running job. Processed pages are preserved for resume."""
    job = JobState.load(settings.jobs_dir, job_id)
    if not job:
        raise HTTPException(404, "Job not found")

    if job.status in (JobStatus.DONE, JobStatus.ERROR, JobStatus.CANCELLED):
        raise HTTPException(400, f"Job already finished (status: {job.status.value})")

    request_cancel()
    logger.info(f"Job {job_id} cancel requested")

    return {"job_id": job_id, "status": "cancelling"}


@app.get("/api/jobs")
async def list_jobs():
    """List all jobs with their status."""
    jobs = []
    if os.path.exists(settings.jobs_dir):
        for job_id in sorted(os.listdir(settings.jobs_dir), reverse=True):
            job = JobState.load(settings.jobs_dir, job_id)
            if job:
                jobs.append({
                    "job_id": job.job_id,
                    "status": job.status.value,
                    "quality": job.quality,
                    "title": job.title,
                    "total_pages": job.total_pages,
                    "current_page": job.current_page,
                    "step": job.step,
                })
    return {"jobs": jobs}


@app.get("/api/status/{job_id}")
async def get_status(job_id: str):
    """Get job processing status."""
    job = JobState.load(settings.jobs_dir, job_id)
    if not job:
        raise HTTPException(404, "Job not found")

    return {
        "job_id": job.job_id,
        "status": job.status.value,
        "quality": job.quality,
        "title": job.title,
        "total_pages": job.total_pages,
        "current_page": job.current_page,
        "step": job.step,
        "error": job.error,
        "estimated_cost": round(job.estimated_cost, 4),
    }


@app.get("/api/download/{job_id}")
async def download_pdf(job_id: str):
    """Download the processed PDF."""
    job = JobState.load(settings.jobs_dir, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if job.status != JobStatus.DONE:
        raise HTTPException(400, f"Job is not done yet (status: {job.status.value})")

    pdf_path = os.path.join(settings.jobs_dir, job_id, "output.pdf")
    if not os.path.exists(pdf_path):
        raise HTTPException(500, "Output PDF not found")

    filename = f"{job.title}.pdf"
    return FileResponse(pdf_path, filename=filename, media_type="application/pdf")


@app.post("/api/process")
async def process_local_file(
    path: str = Form(...),
    quality: str = Form(default="standard"),
    title: str = Form(default=""),
):
    """Process a PDF already on the server (no upload needed)."""
    try:
        q = Quality(quality)
    except ValueError:
        raise HTTPException(400, f"Invalid quality: {quality}. Use: maximum, standard, economy")

    if is_busy():
        raise HTTPException(429, "Server is busy processing another job. Try again later.")

    # Path traversal prevention: resolve symlinks and verify against whitelist
    resolved = os.path.realpath(path)
    if not any(resolved.startswith(os.path.realpath(ap)) for ap in settings.allowed_paths):
        raise HTTPException(
            403,
            f"Access denied: path must be under one of {settings.allowed_paths}",
        )

    if not os.path.exists(resolved):
        raise HTTPException(404, f"File not found: {path}")

    if not resolved.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are accepted")

    job_id = uuid.uuid4().hex[:12]
    job_dir = os.path.join(settings.jobs_dir, job_id)
    os.makedirs(job_dir, exist_ok=True)

    # Symlink instead of copying (use resolved path to prevent symlink attacks)
    pdf_path = os.path.join(job_dir, "input.pdf")
    os.symlink(resolved, pdf_path)

    book_title = title or os.path.splitext(os.path.basename(path))[0]
    job = JobState(job_id=job_id, quality=q.value, title=book_title)
    job.save(settings.jobs_dir)

    asyncio.create_task(run_pipeline(job))
    logger.info(f"Job {job_id} created (local): quality={q.value}, path={path}")

    return {"job_id": job_id, "status": "queued", "quality": q.value, "title": book_title}


@app.get("/api/verification/{job_id}")
async def get_verification_report(job_id: str):
    """Get canonical text verification report for a job."""
    report_path = os.path.join(settings.jobs_dir, job_id, "verification_report.json")
    if not os.path.exists(report_path):
        raise HTTPException(404, "Verification report not found (job may still be processing)")
    return FileResponse(report_path, media_type="application/json")


@app.get("/api/profiles")
async def get_profiles():
    """List available quality profiles."""
    profiles = []
    for q, info in QUALITY_INFO.items():
        profiles.append({
            "id": q.value,
            "name": info["name"],
            "description": info["description"],
            "cost_per_500": info["cost_per_500"],
            "time_per_500": info["time_per_500"],
        })
    return {"profiles": profiles}


@app.get("/", response_class=HTMLResponse)
async def index():
    """Upload UI with quality profile selection."""
    return UPLOAD_HTML


UPLOAD_HTML = '''<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Old Books Pipeline</title>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }

  body {
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    background: #f5f0e8;
    color: #2c1810;
    min-height: 100vh;
  }

  .container {
    max-width: 900px;
    margin: 0 auto;
    padding: 40px 20px;
  }

  h1 {
    text-align: center;
    font-size: 32px;
    color: #8b1a1a;
    margin-bottom: 8px;
    letter-spacing: 2px;
  }

  .subtitle {
    text-align: center;
    color: #666;
    margin-bottom: 40px;
    font-size: 16px;
  }

  /* Profile cards */
  .profiles {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;
    margin-bottom: 32px;
  }

  .profile-card {
    border: 2px solid #ddd;
    border-radius: 12px;
    padding: 20px;
    cursor: pointer;
    transition: all 0.2s;
    background: white;
  }

  .profile-card:hover {
    border-color: #8b1a1a;
    box-shadow: 0 4px 12px rgba(139, 26, 26, 0.15);
  }

  .profile-card.selected {
    border-color: #8b1a1a;
    background: #fef7f0;
    box-shadow: 0 4px 12px rgba(139, 26, 26, 0.2);
  }

  .profile-card h3 {
    color: #8b1a1a;
    margin-bottom: 8px;
    font-size: 20px;
  }

  .profile-card .desc {
    font-size: 13px;
    color: #666;
    margin-bottom: 12px;
    line-height: 1.5;
  }

  .profile-card .meta {
    font-size: 12px;
    color: #888;
  }

  .profile-card .meta .cost {
    font-weight: bold;
    color: #2c1810;
    font-size: 16px;
  }

  /* Upload area */
  .upload-area {
    border: 3px dashed #ccc;
    border-radius: 16px;
    padding: 60px 40px;
    text-align: center;
    background: white;
    transition: all 0.2s;
    cursor: pointer;
    margin-bottom: 24px;
  }

  .upload-area.dragover {
    border-color: #8b1a1a;
    background: #fef7f0;
  }

  .upload-area.has-file {
    border-color: #4a7;
    background: #f0faf4;
  }

  .upload-area .icon {
    font-size: 48px;
    margin-bottom: 16px;
  }

  .upload-area .text {
    font-size: 18px;
    color: #666;
  }

  .upload-area .filename {
    font-size: 16px;
    color: #2c1810;
    font-weight: bold;
    margin-top: 8px;
  }

  /* Title input */
  .title-row {
    margin-bottom: 24px;
  }

  .title-row label {
    display: block;
    font-size: 14px;
    color: #666;
    margin-bottom: 6px;
  }

  .title-row input {
    width: 100%;
    padding: 10px 14px;
    border: 2px solid #ddd;
    border-radius: 8px;
    font-size: 16px;
    font-family: inherit;
  }

  .title-row input:focus {
    outline: none;
    border-color: #8b1a1a;
  }

  /* Submit button */
  .submit-btn {
    display: block;
    width: 100%;
    padding: 16px;
    background: #8b1a1a;
    color: white;
    border: none;
    border-radius: 12px;
    font-size: 18px;
    font-weight: bold;
    cursor: pointer;
    transition: background 0.2s;
    letter-spacing: 1px;
  }

  .submit-btn:hover { background: #a02020; }
  .submit-btn:disabled { background: #ccc; cursor: not-allowed; }

  /* Progress */
  .progress-section {
    display: none;
    background: white;
    border-radius: 16px;
    padding: 32px;
    margin-top: 32px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.08);
  }

  .progress-section.visible { display: block; }

  .progress-bar-container {
    background: #eee;
    border-radius: 8px;
    height: 24px;
    margin: 16px 0;
    overflow: hidden;
  }

  .progress-bar {
    background: linear-gradient(90deg, #8b1a1a, #c04040);
    height: 100%;
    border-radius: 8px;
    transition: width 0.5s;
    width: 0%;
  }

  .progress-text {
    font-size: 14px;
    color: #666;
  }

  .progress-status {
    font-size: 18px;
    font-weight: bold;
    color: #2c1810;
  }

  .download-btn {
    display: inline-block;
    padding: 14px 32px;
    background: #4a7;
    color: white;
    text-decoration: none;
    border-radius: 10px;
    font-size: 16px;
    font-weight: bold;
    margin-top: 16px;
  }

  .error-text { color: #c00; font-weight: bold; }

  @media (max-width: 700px) {
    .profiles { grid-template-columns: 1fr; }
    .container { padding: 20px 12px; }
  }
</style>
</head>
<body>
<div class="container">
  <h1>OLD BOOKS PIPELINE</h1>
  <p class="subtitle">Upload a scanned book PDF &rarr; get a modern Russian translation as PDF</p>

  <!-- Quality profile (single) -->
  <div style="background: white; border-radius: 12px; padding: 20px; margin-bottom: 24px; border: 2px solid #8b1a1a;">
    <h3 style="color: #8b1a1a; margin-bottom: 8px;">Claude Sonnet Vision</h3>
    <div style="font-size: 13px; color: #666; margin-bottom: 8px;">OCR + translation in one call. Best quality for Church Slavonic texts.</div>
    <div style="font-size: 14px; color: #2c1810;"><b>$3-5</b> / 500 pages &middot; ~20-30 min</div>
  </div>

  <!-- Upload area -->
  <div class="upload-area" id="dropZone" onclick="fileInput.click()">
    <div class="icon">&#128218;</div>
    <div class="text">Drop PDF here or click to select</div>
    <div class="filename" id="fileName"></div>
    <input type="file" id="fileInput" accept=".pdf" style="display:none" onchange="handleFile(this.files[0])">
  </div>

  <!-- Title -->
  <div class="title-row">
    <label for="bookTitle">Book title (optional)</label>
    <input type="text" id="bookTitle" placeholder="e.g. Часослов">
  </div>

  <!-- Submit -->
  <button class="submit-btn" id="submitBtn" onclick="startUpload()" disabled>Upload & Process</button>

  <!-- Progress -->
  <div class="progress-section" id="progressSection">
    <div class="progress-status" id="progressStatus">Processing...</div>
    <div class="progress-bar-container">
      <div class="progress-bar" id="progressBar"></div>
    </div>
    <div class="progress-text" id="progressText"></div>
    <button class="submit-btn" id="cancelBtn" onclick="cancelJob()" style="background:#c00;display:none;margin-top:16px;">Cancel</button>
    <div id="downloadArea"></div>
  </div>
</div>

<script>
let selectedFile = null;
let selectedQuality = 'maximum';
let activeJobId = null;

const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const fileName = document.getElementById('fileName');
const submitBtn = document.getElementById('submitBtn');

function handleFile(file) {
  if (!file || !file.name.toLowerCase().endsWith('.pdf')) {
    alert('Please select a PDF file');
    return;
  }
  selectedFile = file;
  fileName.textContent = file.name + ' (' + (file.size / 1024 / 1024).toFixed(1) + ' MB)';
  dropZone.classList.add('has-file');
  submitBtn.disabled = false;

  // Auto-fill title from filename
  const titleInput = document.getElementById('bookTitle');
  if (!titleInput.value) {
    titleInput.value = file.name.replace(/\\.pdf$/i, '');
  }
}

// Drag & drop
dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('dragover'); });
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
dropZone.addEventListener('drop', e => {
  e.preventDefault();
  dropZone.classList.remove('dragover');
  if (e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]);
});

async function startUpload() {
  if (!selectedFile) return;
  submitBtn.disabled = true;
  submitBtn.textContent = 'Uploading...';

  const formData = new FormData();
  formData.append('file', selectedFile);
  formData.append('quality', selectedQuality);
  formData.append('title', document.getElementById('bookTitle').value);

  try {
    const res = await fetch('/api/upload', { method: 'POST', body: formData });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || 'Upload failed');
    }
    const data = await res.json();
    showProgress(data.job_id);
  } catch (e) {
    alert('Error: ' + e.message);
    submitBtn.disabled = false;
    submitBtn.textContent = 'Upload & Process';
  }
}

function showProgress(jobId) {
  activeJobId = jobId;
  const section = document.getElementById('progressSection');
  section.classList.add('visible');
  document.getElementById('cancelBtn').style.display = 'block';
  pollStatus(jobId);
}

async function cancelJob() {
  if (!activeJobId) return;
  if (!confirm('Cancel processing? Processed pages will be saved.')) return;
  try {
    await fetch('/api/cancel/' + activeJobId, { method: 'POST' });
    document.getElementById('cancelBtn').style.display = 'none';
  } catch (e) {
    alert('Cancel failed: ' + e.message);
  }
}

async function pollStatus(jobId) {
  const statusEl = document.getElementById('progressStatus');
  const barEl = document.getElementById('progressBar');
  const textEl = document.getElementById('progressText');
  const downloadEl = document.getElementById('downloadArea');
  const cancelBtn = document.getElementById('cancelBtn');

  while (true) {
    try {
      const res = await fetch('/api/status/' + jobId);
      const data = await res.json();

      const pct = data.total_pages > 0
        ? Math.round((data.current_page / data.total_pages) * 100)
        : 0;

      statusEl.textContent = data.step || data.status;

      if (data.status === 'done') {
        barEl.style.width = '100%';
        statusEl.textContent = 'Complete!';
        textEl.textContent = `${data.total_pages} pages processed. Estimated cost: $${data.estimated_cost}`;
        downloadEl.innerHTML = `<a class="download-btn" href="/api/download/${jobId}">&#11015; Download PDF</a>`;
        submitBtn.textContent = 'Upload & Process';
        submitBtn.disabled = false;
        cancelBtn.style.display = 'none';
        activeJobId = null;
        return;
      }

      if (data.status === 'error' || data.status === 'cancelled') {
        const label = data.status === 'cancelled' ? 'Cancelled' : 'Error';
        const msg = data.status === 'cancelled'
          ? `Cancelled at page ${data.current_page}/${data.total_pages}. Cost: $${data.estimated_cost}`
          : (data.error || 'Unknown error');
        statusEl.innerHTML = `<span class="error-text">${label}: ${msg}</span>`;
        submitBtn.textContent = 'Upload & Process';
        submitBtn.disabled = false;
        cancelBtn.style.display = 'none';
        activeJobId = null;
        return;
      }

      barEl.style.width = pct + '%';
      textEl.textContent = `Page ${data.current_page}/${data.total_pages} | Cost: $${data.estimated_cost}`;

    } catch (e) {
      console.error('Poll error:', e);
    }

    await new Promise(r => setTimeout(r, 2000));
  }
}

// On page load: check for active jobs
(async function checkActiveJobs() {
  try {
    const res = await fetch('/api/jobs');
    const data = await res.json();
    const active = data.jobs.find(j => !['done', 'error'].includes(j.status));
    if (active) {
      submitBtn.disabled = true;
      submitBtn.textContent = 'Job in progress...';
      showProgress(active.job_id);
    }
  } catch(e) {}
})();
</script>
</body>
</html>'''


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port)
