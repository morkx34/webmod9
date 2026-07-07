# webmod9 — วิธีรันและส่งมอบ

แอป Flask สร้างลาย Mod9 pattern พร้อม designer UI, auth, และ export รูป

## โครงสร้างโปรเจกต์

```
open.py              # Flask app หลัก
db.py                # SQLite (users, saved designs)
templates/           # หน้า home, design, profile
static/css|js/       # ไฟล์ static ในอนาคต (ตอนนี้ CSS/JS อยู่ใน template)
instance/            # SQLite DB (สร้างอัตโนมัติ, ไม่ commit)
scripts/             # server-setup.sh สำหรับ VPS ครั้งแรก
.github/workflows/   # deploy อัตโนมัติเมื่อ push main
```

## รันบนเครื่อง (พัฒนา)

```powershell
cd webmod9
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python open.py
```

เปิด http://127.0.0.1:5000

## รันด้วย Docker (แนะนำสำหรับ deploy / ส่งโรงเรียน)

```bash
docker compose up -d --build
```

เปิด http://localhost:8000

- หน้า `/` — หน้าแรก
- หน้า `/design` — designer
- หน้า `/profile` — โปรไฟล์ / theme

ตั้ง `FLASK_SECRET_KEY` ใน `.env` หรือ environment ก่อน production

## Deploy บน VPS (Oracle / Ubuntu)

ครั้งแรก:

```bash
bash scripts/server-setup.sh https://github.com/<user>/webmod9.git
```

หลังจากนั้น push ขึ้น `main` → GitHub Actions จะ SSH เข้า server และ `docker compose up -d --build`

ต้องตั้ง GitHub Secrets: `SSH_HOST`, `SSH_USER`, `SSH_PRIVATE_KEY`, `DEPLOY_PATH` (และ `SSH_PORT` ถ้าไม่ใช่ 22)

## ทีมแบ่งงาน (แนะนำ)

| ส่วน | ไฟล์หลัก |
|------|----------|
| Frontend | `templates/*.html`, `static/` |
| Backend | `open.py`, `db.py` |
| DevOps | `Dockerfile`, `docker-compose.yml`, `.github/workflows/` |
