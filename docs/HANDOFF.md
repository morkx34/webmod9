# webmod9 — วิธีรันและส่งมอบ

แอป Flask สร้างลาย Mod9 pattern พร้อม designer UI, auth, และ export รูป

## โครงสร้างโปรเจกต์

```
open.py              # Flask app หลัก
db.py                # SQLite (local) หรือ PostgreSQL ผ่าน DATABASE_URL
templates/           # หน้า home, design, profile
static/css|js/       # ไฟล์ static ในอนาคต (ตอนนี้ CSS/JS อยู่ใน template)
instance/            # SQLite DB เมื่อไม่ตั้ง DATABASE_URL (สร้างอัตโนมัติ, ไม่ commit)
scripts/             # server-setup.sh สำหรับ VPS ครั้งแรก
.github/workflows/   # deploy อัตโนมัติเมื่อ push main
```

## ฐานข้อมูล

| โหมด | เมื่อไหร่ | ตั้งค่า |
|------|-----------|---------|
| **SQLite** (ค่าเริ่มต้น) | พัฒนาบนเครื่อง / Docker ไม่มี `DATABASE_URL` | ไม่ต้องทำอะไร — DB อยู่ที่ `instance/webmod9.db` |
| **PostgreSQL** | Deploy บน Neon + Render / production | ตั้ง `DATABASE_URL` ใน environment |

คัดลอก `.env.example` เป็น `.env` แล้วใส่ค่าที่ต้องการ (ไฟล์ `.env` ไม่ถูก commit)

```powershell
copy .env.example .env
```

แอปจะสร้างตาราง `users` และ `designs` อัตโนมัติเมื่อรันครั้งแรก (`init_db`)

### ตั้งค่า Neon (PostgreSQL ฟรี) — ทีละขั้น

1. ไปที่ [neon.tech](https://neon.tech) แล้วสมัครบัญชี (ฟรี)
2. กด **New Project** → ตั้งชื่อโปรเจกต์ (เช่น `webmod9`)
3. หลังสร้างเสร็จ ไปที่ **Dashboard → Connection details**
4. เลือก **Connection string** แบบ `postgresql://...` แล้วกด Copy
5. ใส่ใน environment:
   - **บนเครื่อง:** แก้ `.env` → `DATABASE_URL=postgresql://...`
   - **Render:** Web Service → **Environment** → Add `DATABASE_URL` (วาง connection string จาก Neon)
6. ตั้ง `FLASK_SECRET_KEY` เป็นค่าสุ่มยาว ๆ (production)
7. Deploy / รันแอป — ตารางจะถูกสร้างอัตโนมัติ

**รูปแบบ `DATABASE_URL` (ตัวอย่าง — ไม่ใช่ของจริง):**

```
postgresql://neondb_owner:YOUR_PASSWORD@ep-cool-name-12345678.ap-southeast-1.aws.neon.tech/neondb?sslmode=require
```

> Neon บางครั้งให้ `postgres://` — แอปจะแปลงเป็น `postgresql://` ให้อัตโนมัติ

### Deploy บน Render (ทางเลือก)

1. Push โค้ดขึ้น GitHub
2. Render → **New → Blueprint** → เลือก repo (มี `render.yaml`)
3. ตั้ง `DATABASE_URL` จาก Neon ใน Environment (ค่า `sync: false` ใน blueprint = ใส่เองใน dashboard)
4. Deploy — Docker image จะรัน gunicorn ที่พอร์ต 8000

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

ตั้ง `FLASK_SECRET_KEY` และ `DATABASE_URL` (ถ้าใช้ Neon) ใน `.env` หรือ environment ก่อน production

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
