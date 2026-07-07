# Deploy webmod9 บน Render + Neon (คู่มือทีละขั้น)

คู่มือนี้สอน deploy แอป **webmod9** (Flask + Docker) ขึ้น **Render** (โฮสต์ฟรี) โดยใช้ **Neon** เป็นฐานข้อมูล PostgreSQL ฟรี

> **สิ่งที่คุณต้องทำเองในเบราว์เซอร์:** สมัคร/ล็อกอิน Neon, สมัคร/ล็อกอิน Render, วางค่า environment 2 ตัว (`DATABASE_URL`, `FLASK_SECRET_KEY`) — ส่วนโค้ดและ config ใน repo พร้อมแล้ว

---

## สรุปสั้น ๆ

| ขั้นตอน | ทำอะไร |
|---------|--------|
| 1 | สร้าง PostgreSQL บน Neon → คัดลอก connection string |
| 2 | Push โค้ดขึ้น GitHub (repo: `mymaecutie-wq/webmod9`) |
| 3 | สร้าง Web Service บน Render จาก Blueprint หรือ Docker |
| 4 | วาง `DATABASE_URL` และ `FLASK_SECRET_KEY` ใน Environment |
| 5 | Deploy → เปิด URL ที่ Render ให้ |

**URL ที่จะได้:** `https://webmod9.onrender.com` (หรือชื่อที่ Render สร้างให้ เช่น `https://webmod9-xxxx.onrender.com`)

---

## สิ่งที่ต้องเตรียม

- บัญชี [GitHub](https://github.com) (มี repo โค้ดแล้ว)
- บัญชี [Neon](https://neon.tech) (ฟรี)
- บัญชี [Render](https://render.com) (ฟรี)
- เวลาประมาณ 15–20 นาที

---

## ส่วนที่ 1: สร้างฐานข้อมูลบน Neon

### 1.1 สมัครและเข้าสู่ระบบ

1. เปิดเบราว์เซอร์ไปที่ **https://neon.tech**
2. กดปุ่ม **Sign up** (มุมขวาบน)
3. สมัครด้วย GitHub หรือ Google หรืออีเมล — เลือกวิธีที่สะดวก
4. ยืนยันอีเมลถ้าระบบขอ

### 1.2 สร้างโปรเจกต์ใหม่

1. หลังล็อกอิน จะเห็นหน้า **Dashboard**
2. กดปุ่ม **New Project** (หรือ **Create a project**)
3. ตั้งชื่อโปรเจกต์ เช่น `webmod9`
4. เลือก **Region** ที่ใกล้ไทยที่สุด เช่น:
   - `AWS Asia Pacific (Singapore)` หรือ
   - `AWS Asia Pacific (Tokyo)`
5. เลือก **PostgreSQL version** ค่าเริ่มต้น (เช่น 16) — ไม่ต้องเปลี่ยน
6. กด **Create Project**
7. รอสักครู่จนโปรเจกต์สร้างเสร็จ

### 1.3 คัดลอก Connection String

1. ในหน้าโปรเจกต์ Neon ให้หาแถบ **Connection details** หรือ **Dashboard**
2. มองหาส่วน **Connection string**
3. เลือกโหมด **URI** หรือ **Connection string** (ไม่ใช่แค่ host อย่างเดียว)
4. ตรวจว่า prefix เป็น `postgresql://` หรือ `postgres://` (ทั้งสองแบบใช้ได้ — แอปแปลงให้อัตโนมัติ)
5. กดปุ่ม **Copy** เพื่อคัดลอกทั้งสตริง

**ตัวอย่างรูปแบบ (ไม่ใช่ของจริง — อย่าแชร์ของจริง):**

```
postgresql://neondb_owner:AbCdEf123456@ep-cool-name-12345678.ap-southeast-1.aws.neon.tech/neondb?sslmode=require
```

6. เก็บสตริงนี้ไว้ในที่ปลอดภัย (Notepad ชั่วคราว) — จะใช้เป็น `DATABASE_URL` บน Render

> **สำคัญ:** Connection string มีรหัสผ่าน — อย่า commit ลง GitHub หรือแชร์ในที่สาธารณะ

### 1.4 (ทางเลือก) ทดสอบบนเครื่องก่อน

```powershell
cd C:\Users\USER\OneDrive\webmod9
copy .env.example .env
# แก้ .env ใส่ DATABASE_URL=postgresql://...
docker compose up -d --build
```

เปิด http://localhost:8000 — ถ้าสมัครสมาชิกได้ แปลว่า Neon ใช้งานได้

---

## ส่วนที่ 2: Push โค้ดขึ้น GitHub

ถ้า repo มีโค้ดล่าสุดแล้ว ข้ามขั้นนี้ได้

```powershell
cd C:\Users\USER\OneDrive\webmod9
git add .
git commit -m "Prepare Render + Neon deploy"
git push origin main
```

ตรวจว่า repo **https://github.com/mymaecutie-wq/webmod9** มีไฟล์เหล่านี้:

- `Dockerfile`
- `render.yaml`
- `open.py`, `db.py`
- `requirements.txt`

---

## ส่วนที่ 3: Deploy บน Render

มี **2 วิธี** — แนะนำ **วิธี A (Blueprint)** เพราะ repo มี `render.yaml` อยู่แล้ว

---

### วิธี A: Blueprint (แนะนำ)

#### 3A.1 เข้าสู่ระบบ Render

1. เปิด **https://render.com**
2. กด **Get Started** หรือ **Sign In**
3. ล็อกอินด้วย GitHub (แนะนำ — จะเชื่อม repo ได้ง่าย)

#### 3A.2 สร้าง Blueprint

1. ใน Dashboard กด **New +** (มุมขวาบน)
2. เลือก **Blueprint**
3. ถ้ายังไม่ได้เชื่อม GitHub:
   - กด **Connect account** หรือ **Configure account**
   - อนุญาต Render เข้าถึง GitHub
   - เลือก repo `mymaecutie-wq/webmod9` (หรือ **All repositories**)
4. เลือก repository **webmod9**
5. Render จะอ่านไฟล์ `render.yaml` และแสดงบริการที่จะสร้าง:
   - **webmod9** — Web Service, Docker, Free plan, Region Singapore
6. กด **Apply** หรือ **Create Blueprint**

#### 3A.3 ตั้งค่า Environment Variables

หลัง Blueprint สร้าง service:

1. ไปที่ service **webmod9** ใน Dashboard
2. เมนูซ้าย → **Environment**
3. ตรวจสอบตัวแปร:

| Key | Value | หมายเหตุ |
|-----|-------|----------|
| `FLASK_SECRET_KEY` | *(อาจถูก generate อัตโนมัติแล้ว)* | ถ้ายังไม่มี ให้สร้างเอง (ดูด้านล่าง) |
| `DATABASE_URL` | วาง connection string จาก Neon | **ต้องใส่เอง** |

**วิธีสร้าง `FLASK_SECRET_KEY`:**

PowerShell (Windows):

```powershell
-join ((1..32) | ForEach-Object { '{0:x2}' -f (Get-Random -Maximum 256) })
```

หรือถ้ามี OpenSSL:

```bash
openssl rand -hex 32
```

คัดลอกผลลัพธ์ (64 ตัวอักษร hex) ไปวางใน Render

**ตัวอย่าง (ไม่ใช่ของจริง):**

```
FLASK_SECRET_KEY=a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456
DATABASE_URL=postgresql://neondb_owner:YOUR_PASSWORD@ep-xxxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require
```

4. กด **Save Changes**
5. Render จะ **redeploy** อัตโนมัติ

#### 3A.4 รอ Deploy เสร็จ

1. ไปที่แท็บ **Logs**
2. รอจนเห็นข้อความประมาณ:
   ```
   Listening at: http://0.0.0.0:10000
   ```
   (พอร์ตอาจเป็น 10000 หรือค่าอื่นที่ Render กำหนด — แอปอ่านจาก `$PORT` อัตโนมัติ)
3. สถานะเปลี่ยนเป็น **Live** (สีเขียว)
4. กด URL ด้านบน เช่น `https://webmod9.onrender.com`

---

### วิธี B: สร้าง Web Service จาก Docker เอง (ไม่ใช้ Blueprint)

ใช้เมื่อไม่ต้องการ Blueprint หรือ Blueprint มีปัญหา

1. Render Dashboard → **New +** → **Web Service**
2. **Connect** repository `mymaecutie-wq/webmod9`
3. ตั้งค่า:

| ช่อง | ค่า |
|------|-----|
| **Name** | `webmod9` |
| **Region** | Singapore |
| **Branch** | `main` |
| **Runtime** | **Docker** |
| **Instance Type** | **Free** |

4. **Environment Variables** — Add:

| Key | Value |
|-----|-------|
| `FLASK_SECRET_KEY` | สร้างด้วย `openssl rand -hex 32` |
| `DATABASE_URL` | connection string จาก Neon |

5. **Advanced** (ถ้ามี):
   - **Health Check Path:** `/`
6. กด **Create Web Service**
7. รอ build และ deploy

---

## ส่วนที่ 4: ตรวจสอบหลัง Deploy

1. เปิด URL ของ Render (เช่น `https://webmod9.onrender.com`)
2. หน้าแรกโหลดได้ — มีลาย pattern
3. ไป `/design` — designer ทำงาน
4. สมัครสมาชิกใหม่ → ล็อกอิน → บันทึกลายใน `/profile`
5. ถ้าทุกอย่างผ่าน = deploy สำเร็จ

**ตารางในฐานข้อมูล** (`users`, `designs`) ถูกสร้างอัตโนมัติครั้งแรกที่แอปรัน (`init_db` ใน `open.py`)

---

## รายการ services ใน `render.yaml`

```yaml
services:
  - type: web
    name: webmod9
    runtime: docker
    plan: free
    region: singapore
    healthCheckPath: /
    autoDeploy: true
    envVars:
      - key: FLASK_SECRET_KEY
        generateValue: true
      - key: DATABASE_URL
        sync: false
```

| ฟิลด์ | ความหมาย |
|-------|----------|
| `type: web` | Web service รับ HTTP |
| `runtime: docker` | Build จาก `Dockerfile` ใน repo |
| `plan: free` | แผนฟรี (อาจ sleep หลังไม่มี traffic ~15 นาที) |
| `region: singapore` | เซิร์ฟเวอร์ใกล้ไทย |
| `healthCheckPath: /` | Render เช็คว่าแอปตอบที่หน้าแรก |
| `FLASK_SECRET_KEY` + `generateValue` | Render สุ่มให้ (หรือแก้ใน dashboard ได้) |
| `DATABASE_URL` + `sync: false` | คุณวางค่า Neon เองใน dashboard |

---

## แก้ปัญหา (Troubleshooting)

### Deploy ล้มเหลว / Build failed

- เปิด **Logs** ใน Render อ่านบรรทัดสีแดงท้ายสุด
- ตรวจว่า `requirements.txt` ติดตั้งครบ (มี `gunicorn`, `psycopg2-binary`)
- ตรวจว่า `Dockerfile` อยู่ที่ root ของ repo

### Deploy สำเร็จแต่เปิดเว็บไม่ได้ / 502 Bad Gateway

**สาเหตุที่พบบ่อย:** Gunicorn bind พอร์ตผิด

แอปต้องฟังที่ `0.0.0.0:$PORT` — ใน `Dockerfile` ตั้งไว้แล้ว:

```dockerfile
CMD ["sh", "-c", "exec gunicorn -w 2 -b 0.0.0.0:${PORT:-8000} --timeout 120 open:app"]
```

ถ้ายัง error ให้ redeploy หลัง pull โค้ดล่าสุด

### Health check failed

- ตรวจว่า `healthCheckPath: /` ใน `render.yaml`
- หน้า `/` ต้องตอบ HTTP 200 (ไม่ต้องล็อกอิน)
- ดู Logs ว่า gunicorn ขึ้นหรือยัง

### สมัครสมาชิกไม่ได้ / 500 Internal Server Error

**มักเกิดจาก `DATABASE_URL` ผิด**

1. ไป Neon → Connection details → Copy ใหม่
2. Render → Environment → แก้ `DATABASE_URL`
3. ต้องมี `?sslmode=require` ท้าย URL (Neon มักใส่ให้แล้ว)
4. Save → รอ redeploy

**ทดสอบใน Logs:** ถ้าเห็น `psycopg2.OperationalError` หรือ `connection refused` = URL ผิดหรือ Neon ปิด

### `postgres://` vs `postgresql://`

Neon บางครั้งให้ `postgres://` — แอปใน `db.py` แปลงเป็น `postgresql://` อัตโนมัติ ไม่ต้องแก้เอง

### เว็บช้า / โหลดนานครั้งแรก

แผน **Free** ของ Render จะ **sleep** เมื่อไม่มีคนเข้า ~15 นาที — ครั้งแรกหลัง sleep อาจรอ 30–60 วินาที ถือว่าปกติ

### Session หลุดหลัง redeploy

ถ้า `FLASK_SECRET_KEY` เปลี่ยนทุกครั้งที่ deploy ผู้ใช้จะถูก logout — ตั้งค่า `FLASK_SECRET_KEY` คงที่ใน Environment แล้วอย่าลบ

### Matplotlib / รูป pattern ไม่ขึ้น

- ดู Logs ว่ามี error จาก matplotlib หรือไม่
- `Dockerfile` ติดตั้ง `libfreetype6`, `fonts-dejavu-core` แล้ว
- ลองเปิด `/plot.png?mode=multiplication` โดยตรง

---

## Environment variables สรุป

| ตัวแปร | บังคับบน Render? | ที่มา |
|--------|------------------|-------|
| `DATABASE_URL` | **ใช่** (ถ้าใช้ Neon) | คัดลอกจาก Neon Dashboard |
| `FLASK_SECRET_KEY` | **ใช่** | Render generate หรือ `openssl rand -hex 32` |
| `PORT` | ไม่ต้องตั้ง | Render กำหนดให้อัตโนมัติ |

**อย่า commit** ค่าจริงลง Git — ใช้ Render Environment เท่านั้น

---

## อัปเดตโค้ดในอนาคต

1. Push ขึ้น `main` บน GitHub
2. ถ้า `autoDeploy: true` ใน `render.yaml` — Render จะ build ใหม่อัตโนมัติ
3. ดู progress ที่แท็บ **Events** / **Logs**

---

## ลิงก์ที่เกี่ยวข้อง

- Repo: https://github.com/mymaecutie-wq/webmod9
- Neon: https://console.neon.tech
- Render: https://dashboard.render.com
- Render Blueprint docs: https://render.com/docs/blueprint-spec

---

## Checklist ก่อนส่งงาน / โชว์ครู

- [ ] Neon project สร้างแล้ว
- [ ] `DATABASE_URL` ใส่ใน Render แล้ว
- [ ] `FLASK_SECRET_KEY` ตั้งแล้ว (ไม่ใช่ค่า dev)
- [ ] Deploy สถานะ **Live**
- [ ] เปิด URL ได้ หน้าแรกโหลด
- [ ] สมัคร / ล็อกอิน / บันทึกลายได้
- [ ] Export รูปจาก designer ได้
