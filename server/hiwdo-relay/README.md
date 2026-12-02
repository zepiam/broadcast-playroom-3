# BP3 Hiwdo Relay

เซิร์ฟเวอร์เล็กๆ ตัวกลาง สำหรับรับโดเนทจาก Hiwdo แล้วส่งต่อให้ Broadcast Playroom 3 (BP3) ที่เปิดอยู่ในเครื่องของสตรีมเมอร์

**ทำไมต้องมี:** Hiwdo ส่งโดเนทแบบ Webhook ได้อย่างเดียว คือส่ง HTTP POST ไปที่ URL แบบ https สาธารณะ แต่ BP3 รันอยู่ในเครื่องของสตรีมเมอร์ Hiwdo จึงส่งเข้าไปตรงๆ ไม่ได้ เซิร์ฟเวอร์ตัวนี้เลยรับไว้แทน แล้วรอให้ BP3 มาดึงไป

```
คนดูโดเนท → Hiwdo ──POST──▶ relay (เซิร์ฟเวอร์นี้) ◀──ถือสายรอ── BP3 ในเครื่องสตรีมเมอร์ → แจ้งเตือนบน OBS
```

- **ไม่มีบัญชีผู้ใช้และไม่ต้องตั้งค่าต่อสตรีมเมอร์:** BP3 สุ่มรหัสลับของตัวเอง ลิงก์ Webhook คำนวณจากรหัสนั้นแบบทางเดียว คนที่เห็นลิงก์จึงอ่านโดเนทไม่ได้
- **เซิร์ฟเวอร์ไม่รู้ Secret ของ Hiwdo และไม่ถอดข้อมูลโดเนท:** เก็บข้อมูลไว้ตามที่ได้รับมาทุกไบต์ แล้วให้ BP3 ตรวจลายเซ็น (HMAC-SHA256) เอง ถ้ามีคนยิงโดเนทปลอมเข้ามา BP3 จะทิ้ง
- **เก็บแค่ชั่วคราว:** BP3 ดึงไปแล้วลบทันที ถ้าไม่มีใครมาดึง ลบเองภายใน 24 ชั่วโมง ไม่มีการเขียนเนื้อหาโดเนทลง log
- **BP3 ไม่ต้องถามซ้ำทุกไม่กี่วินาที:** BP3 ส่งคำขอมาแล้วเซิร์ฟเวอร์ถือสายไว้สูงสุด 25 วินาที พอมีโดเนทเข้ามาก็ตอบทันที (long pull) แจ้งเตือนจึงขึ้นภายในประมาณ 1 วินาที และใช้ทรัพยากรน้อย

---

## สิ่งที่ต้องมี

- **Node.js 18 ขึ้นไป** (ทดสอบแล้วบน Node 22)
- **โดเมนที่มี https ใบรับรองถูกต้อง บน port 443** ตามข้อกำหนดของ Hiwdo:
  - ใช้ได้เฉพาะ port 443 หรือ 8443
  - ห้ามเป็น localhost หรือ IP ภายใน
  - ห้าม redirect เพราะ Hiwdo ไม่ตาม
- **reverse proxy** (nginx หรือ Caddy) อยู่ข้างหน้า ส่งต่อเข้า Node ที่ฟังอยู่บน `127.0.0.1`

## ติดตั้ง

คัดลอกโฟลเดอร์นี้ไปที่เซิร์ฟเวอร์ ไม่ต้องเอาโฟลเดอร์ `node_modules`, `dist`, `data` ไปด้วย แล้วรัน:

```bash
npm ci            # ติดตั้งแพ็กเกจตาม package-lock.json
npm test          # build แล้วรันเทส 18 ข้อ ต้องผ่านทั้งหมด
npm start         # เริ่มเซิร์ฟเวอร์ (ค่าเริ่มต้น http://127.0.0.1:3002)
```

ถ้ารันอยู่ถูกต้อง จะขึ้นบรรทัดนี้:

```
[hiwdo-relay] v1.0.0 listening on http://127.0.0.1:3002  data: /path/to/hiwdo-relay/data
```

### ค่าตั้ง (environment variables)

ไม่ต้องตั้งอะไรเลยก็ใช้ได้ ค่าเริ่มต้นเหมาะกับการใช้งานจริงอยู่แล้ว

| ตัวแปร | ค่าเริ่มต้น | ความหมาย |
|---|---|---|
| `PORT` | `3002` | port ที่ Node ฟัง |
| `HOST` | `127.0.0.1` | ฟังเฉพาะในเครื่อง ให้ proxy เป็นด่านหน้า |
| `BASE_PATH` | (ว่าง) | ถ้าจะวางไว้ใต้ path เช่น `https://example.com/bp3-relay` ให้ตั้ง `BASE_PATH=/bp3-relay` แล้วไม่ต้องตัด path ที่ proxy |
| `DATA_DIR` | `./data` | ที่เก็บโดเนทที่รอ BP3 มาดึง (ไฟล์ JSON เล็กๆ หนึ่งไฟล์ต่อสตรีมเมอร์) |
| `TTL_HOURS` | `24` | โดเนทที่ไม่มีใครมาดึง ลบเมื่อครบเวลานี้ |
| `MAX_ITEMS_PER_INBOX` | `200` | จำนวนโดเนทที่รอได้สูงสุดต่อสตรีมเมอร์ |
| `MAX_INBOXES` | `20000` | จำนวนสตรีมเมอร์สูงสุดที่เซิร์ฟเวอร์รับ เกินแล้วตอบ 503 (Hiwdo ส่งซ้ำให้เอง) |
| `PULL_WAIT_MAX_SECONDS` | `25` | เวลาสูงสุดที่ถือสาย BP3 ไว้ |
| `WEBHOOK_PER_MINUTE` | `120` | จำนวน webhook สูงสุดต่อสตรีมเมอร์ต่อนาที |
| `PULL_PER_MINUTE` | `120` | จำนวนคำขอจาก BP3 สูงสุดต่อสตรีมเมอร์ต่อนาที |
| `FORGET_AFTER_DAYS` | `30` | สตรีมเมอร์ที่ไม่มีโดเนทเข้าเลยนานเท่านี้ ลบไฟล์ของเขาทิ้ง |

### ให้รันตลอดเวลา (เลือกอย่างใดอย่างหนึ่ง)

**pm2**

```bash
npm ci && npm run build
pm2 start dist/src/server.js --name bp3-hiwdo-relay
pm2 save
pm2 startup       # ให้เปิดเองหลังเครื่องรีสตาร์ท (รันคำสั่งที่มันพิมพ์ออกมาอีกที)
```

ถ้าต้องตั้งค่า เช่น `BASE_PATH` ให้ใส่ตอนสั่งครั้งแรก: `BASE_PATH=/bp3-relay pm2 start dist/src/server.js --name bp3-hiwdo-relay`

**systemd** (`/etc/systemd/system/bp3-hiwdo-relay.service`)

```ini
[Unit]
Description=BP3 Hiwdo relay
After=network.target

[Service]
WorkingDirectory=/opt/bp3-hiwdo-relay
ExecStart=/usr/bin/node dist/src/server.js
Environment=PORT=3002
Restart=always
User=www-data

[Install]
WantedBy=multi-user.target
```

ก่อนเปิดใช้ ต้อง `npm ci && npm run build` ในโฟลเดอร์นั้นก่อน แล้วสั่ง:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now bp3-hiwdo-relay
```

ผู้ใช้ที่รัน (`User=`) ต้องเขียนโฟลเดอร์ `data` ได้

### reverse proxy

**nginx**

```nginx
location / {                       # หรือ location /bp3-relay/ ถ้าตั้ง BASE_PATH=/bp3-relay
    proxy_pass http://127.0.0.1:3002;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_read_timeout 60s;        # ต้องนานกว่า 25 วิ (เวลาที่ถือสาย BP3)
    client_max_body_size 128k;
}
```

ถ้าใช้ `location /bp3-relay/` ห้ามใส่ `/` ปิดท้าย `proxy_pass` เพราะ path ต้องส่งต่อไปครบ

**Caddy**

```
relay.example.com {
    reverse_proxy 127.0.0.1:3002
}
```

ถ้าโดเมนผ่าน Cloudflare (proxy สีส้ม) ใช้ได้ Cloudflare รอได้ถึง 100 วินาที เกิน 25 วินาทีพอ แต่ต้องไม่ให้ Cloudflare กันคำขอจากโปรแกรม เพราะทั้ง Hiwdo และ BP3 ไม่ใช่เบราว์เซอร์ ผ่านหน้าตรวจ (challenge) ไม่ได้: ถ้าเปิด Bot Fight Mode, Under Attack Mode หรือ WAF rule ที่ challenge ไว้ ให้ยกเว้น path ของ relay นี้

อย่าเปิด port 3002 ออกอินเทอร์เน็ตตรงๆ ให้เข้าผ่าน proxy เท่านั้น

## เช็คว่าใช้ได้

```bash
curl https://<โดเมน>/health
# {"ok":true,"service":"bp3-hiwdo-relay","version":"1.0.0","api":1}
```

แล้วเช็คว่า POST ผ่าน proxy เข้ามาถึงด้วย (ไม่มีลายเซ็น จึงต้องได้ 401 จาก relay ไม่ใช่ 403/405/502 จาก proxy หรือ Cloudflare):

```bash
curl -i -X POST https://<โดเมน>/hiwdo/00000000000000000000000000000000 -H "Content-Type: application/json" -d "{}"
# HTTP/... 401   และ body {"ok":false,"error":"Invalid signature"}
```

ถ้าได้ผลทั้งสองอย่างจากนอกเซิร์ฟเวอร์ ถือว่าพร้อม **ส่ง URL ฐานกลับมาให้เจ้าของ BP3** เช่น `https://relay.example.com` หรือ `https://example.com/bp3-relay` แล้วฝั่ง BP3 จะทดสอบต่อเอง

## ข้อมูลและความเป็นส่วนตัว

- **ที่เก็บใน `data/`:** ไฟล์ละสตรีมเมอร์ ชื่อไฟล์เป็นรหัสสุ่ม ข้างในเป็นโดเนทที่รอ BP3 มาดึง ซึ่งยังเข้ารหัส base64 ตามที่ Hiwdo ส่งมา
- **อายุข้อมูล:** BP3 ดึงไปแล้วลบทันที ไม่มีใครดึงลบภายใน 24 ชั่วโมง และไม่มีการเก็บประวัติ
- **log:** พิมพ์แค่ตอนเริ่ม ตอนหยุด และตอนมี error ไม่มีชื่อหรือข้อความโดเนท
- **สำรองข้อมูล:** ไม่จำเป็นต้องสำรอง `data/` ถ้าหายไป Hiwdo ส่งซ้ำให้ภายใน 24 ชั่วโมง

## อัปเดตเวอร์ชัน

วางไฟล์ใหม่ทับ (เก็บโฟลเดอร์ `data` ไว้) → `npm ci && npm run build` → รีสตาร์ทโปรเซส BP3 จะต่อสายใหม่เอง

---

## API

เอกสารส่วนนี้ไว้อ้างอิง ถ้าแค่ติดตั้งให้ใช้งาน ไม่ต้องอ่านครับ

### Hiwdo → relay

`POST /hiwdo/{inbox}`

| ส่วน | รายละเอียด |
|---|---|
| `inbox` | hex 32 ตัว |
| body | JSON (Hiwdo ส่ง `{"data":"<base64>"}`) ไม่เกิน 100 kB |
| header ที่ต้องมี | `X-Hiwdo-Signature` |

| ผลตอบกลับ | ความหมาย |
|---|---|
| `200 {"ok":true}` | เก็บแล้ว |
| `400` | body ไม่ใช่ JSON |
| `401` | ไม่มีลายเซ็น |
| `404` | inbox ผิดรูปแบบ |
| `413` | body ใหญ่เกิน |
| `429` | ถี่เกิน |
| `503` | เซิร์ฟเวอร์เต็ม |

ทุกกรณีที่ไม่ใช่ 200 Hiwdo จะส่งซ้ำเอง

`GET /hiwdo/{inbox}` → `200` ไว้ตอบเวลามีระบบมาเปิดลิงก์ดูว่ามีอยู่จริงไหม

### BP3 → relay

ทุกคำขอต้องมี `Authorization: Bearer <read key>` โดย read key เป็น base64url ยาว 32–128 ตัว ส่วน inbox คำนวณจาก `sha256("bp3-hiwdo-inbox:" + key)` แล้วเอา hex 32 ตัวแรก

**`GET /bp3/pull?after={id}&wait={วินาที}`**
1. ลบทุกรายการที่ `id <= after` (BP3 จัดการไปแล้ว)
2. ส่งรายการที่ใหม่กว่า กลับไปครั้งละไม่เกิน 50 รายการ
3. ถ้ายังไม่มีอะไรใหม่และ `wait > 0` ถือสายไว้จนมีโดเนทเข้า หรือครบเวลา

```json
{ "ok": true, "inbox": "…", "items": [ { "id": 1796223194756000, "body": "<base64 ของ body ดิบ>", "signature": "sha256=…", "receivedAt": 1796223194756 } ], "more": false, "serverTime": 1796223194800 }
```

ค่า `id` เพิ่มขึ้นเสมอ (คิดจากเวลา) ถึงแม้ข้อมูลจะหายหรือเซิร์ฟเวอร์รีสตาร์ท

**`GET /bp3/status`** →

```json
{ "ok": true, "inbox": "…", "webhookPath": "/hiwdo/…", "pending": 0, "lastReceivedAt": null, "lastPulledAt": null, "serverTime": … }
```

**`GET /health`** → `{"ok":true,"service":"bp3-hiwdo-relay","version":"1.0.0","api":1}` โดยตัวเลข `api` จะเปลี่ยนเฉพาะเมื่อ BP3 รุ่นเก่าใช้งานต่อไม่ได้

### ทดสอบ

`npm test` รันเทส 18 ข้อ:
- ตัวอย่างลายเซ็นจากคู่มือ Hiwdo คำนวณได้ตรง
- ส่งข้อมูลครบทุกไบต์ และโดเนทปลอมตรวจไม่ผ่าน
- ลบหลังดึง ถือสายแล้วตอบทันที และ BP3 วางสายระหว่างรอได้
- แยกข้อมูลของแต่ละสตรีมเมอร์ออกจากกัน
- คำขอผิดรูปแบบถูกปฏิเสธ
- `BASE_PATH`
- ข้อมูลไม่หายเมื่อรีสตาร์ท
- ลบตามเวลา จำกัดจำนวน และจำกัดความถี่
