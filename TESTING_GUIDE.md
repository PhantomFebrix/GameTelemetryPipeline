# 🎮 Game Telemetry Pipeline - Test Rehberi

Bu rehber tüm özellikleri adım adım test etmeni sağlar.

---

## 📋 Ön Gereksinimler

```bash
# 1. Proje dizinine git
cd "/Users/yasarefeceylan/Documents/Projeler/Game telemetry "

# 2. Virtual environment aktif et
source .venv/bin/activate

# 3. PostgreSQL çalışıyor mu kontrol et
docker ps | grep game_telemetry_db
```

---

## 🧪 TEST 1: API Endpoints

### 1.1 Health Check
```bash
curl http://localhost:8000/health | python3 -m json.tool
```
**Beklenen:** `"status": "healthy", "database": "connected"`

### 1.2 Root Endpoint
```bash
curl http://localhost:8000/ | python3 -m json.tool
```

### 1.3 API Docs (Tarayıcıda aç)
```
http://localhost:8000/docs
```

---

## 🎯 TEST 2: Event Gönderme

### 2.1 Normal Session Start
```bash
curl -X POST http://localhost:8000/event \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "normal_player_1",
    "session_id": "session_001",
    "event_name": "session_start",
    "payload": {"device_type": "mobile", "os": "iOS", "app_version": "1.2.3"}
  }' | python3 -m json.tool
```
**Beklenen:** `is_suspicious: false`

### 2.2 Normal Level Completion
```bash
curl -X POST http://localhost:8000/event \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "normal_player_1",
    "session_id": "session_001",
    "event_name": "level_end",
    "payload": {"level_id": 1, "duration_seconds": 45.5, "score": 5000, "stars": 3}
  }' | python3 -m json.tool
```
**Beklenen:** `is_suspicious: false` (45 saniye > 5 saniye threshold)

### 2.3 Normal Purchase
```bash
curl -X POST http://localhost:8000/event \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "normal_player_1",
    "session_id": "session_001",
    "event_name": "purchase",
    "payload": {"item_id": "gem_pack_small", "amount": 4.99, "currency": "USD"}
  }' | python3 -m json.tool
```
**Beklenen:** `is_suspicious: false` ($4.99 < $1000 threshold)

---

## 🚨 TEST 3: Watchdog Anomaly Detection

### 3.1 SPEEDHACK Tespiti (Cheat)
```bash
curl -X POST http://localhost:8000/event \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "cheater_hacker_123",
    "session_id": "cheat_session",
    "event_name": "level_end",
    "payload": {"level_id": 50, "duration_seconds": 1.5, "score": 99999, "stars": 3}
  }' | python3 -m json.tool
```
**Beklenen:** 
- `is_suspicious: true`
- `suspicion_reason: "[SPEEDHACK] Level completed in 1.50s (threshold: 5.0s)"`

### 3.2 WHALE FRAUD Tespiti (Şüpheli Büyük Alışveriş)
```bash
curl -X POST http://localhost:8000/event \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "whale_fraud_user",
    "session_id": "fraud_session",
    "event_name": "purchase",
    "payload": {"item_id": "mega_diamond_pack", "amount": 5000.00, "currency": "USD"}
  }' | python3 -m json.tool
```
**Beklenen:**
- `is_suspicious: true`
- `suspicion_reason: "[WHALE_FRAUD] Large purchase detected: 5000.00 USD..."`

### 3.3 Şüpheli Eventleri Listele
```bash
curl http://localhost:8000/events/suspicious | python3 -m json.tool
```

---

## 🤖 TEST 4: Data Generator

### 4.1 Kısa Test (10 saniye, az kullanıcı)
```bash
python -m generator.main --users 3 --duration 10
```

### 4.2 Cheater Ağırlıklı Test (%50 cheater)
```bash
python -m generator.main --users 5 --duration 20 --cheater-ratio 0.5
```

### 4.3 Whale Ağırlıklı Test (%30 whale)
```bash
python -m generator.main --users 5 --duration 20 --whale-ratio 0.3
```

### 4.4 Büyük Veri Testi (60 saniye, çok kullanıcı)
```bash
python -m generator.main --users 20 --duration 60 --cheater-ratio 0.1 --whale-ratio 0.05
```

**İzle:** Terminal'de 🚨 emojili suspicious uyarıları göreceksin!

---

## 📊 TEST 5: ETL Pipeline

### 5.1 Tek Seferlik ETL Çalıştır
```bash
python -m etl.etl_job --once
```
**Beklenen Çıktı:**
```
Starting ETL job...
Processing events from ... to ...
Found data for X days
  2026-01-08: DAU=XX, Revenue=$XXXX, Suspicious=X, D1 Retention=X.XX%
ETL job completed successfully ✓
```

### 5.2 Veritabanında Kontrol Et
```bash
docker exec -it game_telemetry_db psql -U telemetry -d game_telemetry -c "SELECT * FROM daily_stats ORDER BY date DESC LIMIT 5;"
```

---

## 📈 TEST 6: Dashboard

### 6.1 Dashboard'u Aç
```
http://localhost:8501
```

### 6.2 Kontrol Edilecekler:
- [ ] **Metric Cards**: DAU, Revenue, Suspicious Count, D1 Retention görünüyor mu?
- [ ] **DAU Chart**: Line chart çiziliyor mu?
- [ ] **Revenue Chart**: Bar chart çiziliyor mu?
- [ ] **Event Distribution**: Pie chart görünüyor mu?
- [ ] **Hourly Activity**: Saatlik aktivite grafiği var mı?
- [ ] **Suspicious Events Table**: Şüpheli eventler listeleniyor mu?
- [ ] **Sidebar**: Days slider ve auto-refresh checkbox çalışıyor mu?

---

## 🤖 TEST 7: MCP Server (Claude Desktop için)

### 7.1 MCP Server'ı Manuel Test Et
```bash
python -m mcp_server.server
```
(Ctrl+C ile çık)

### 7.2 Claude Desktop Konfigürasyonu

Dosyayı aç/oluştur:
```bash
mkdir -p ~/Library/Application\ Support/Claude
nano ~/Library/Application\ Support/Claude/claude_desktop_config.json
```

Bu içeriği yapıştır:
```json
{
  "mcpServers": {
    "game-telemetry": {
      "command": "/Users/yasarefeceylan/Documents/Projeler/Game telemetry /.venv/bin/python",
      "args": ["-m", "mcp_server.server"],
      "cwd": "/Users/yasarefeceylan/Documents/Projeler/Game telemetry "
    }
  }
}
```

### 7.3 Claude Desktop'ı Yeniden Başlat
Sonra Claude'a şunları sor:
- "game-telemetry veritabanından son 10 şüpheli kullanıcıyı göster"
- "DAU istatistiklerini getir"
- "cheater_hacker_123 kullanıcısını speedhack nedeniyle banla"

---

## 🔔 TEST 8: Discord Webhook (Simülasyon)

Discord webhook şu an simüle ediliyor (log'a yazıyor). Gerçek webhook için:

### 8.1 .env Dosyası Oluştur
```bash
echo 'DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/YOUR_WEBHOOK_ID/YOUR_WEBHOOK_TOKEN' > .env
```

### 8.2 Uvicorn'u Yeniden Başlat
```bash
# Ctrl+C ile durdur, sonra:
uvicorn api.main:app --reload
```

### 8.3 Şüpheli Event Gönder ve Terminalde İzle
```bash
curl -X POST http://localhost:8000/event \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "discord_test_cheater",
    "session_id": "test_session",
    "event_name": "level_end",
    "payload": {"level_id": 1, "duration_seconds": 0.5, "score": 99999}
  }'
```

**Uvicorn terminalinde göreceksin:**
```
🚨 ALERT: Suspicious activity detected - {...}
```

---

## 🧪 TEST 9: Unit Tests

### 9.1 Tüm Testleri Çalıştır
```bash
pytest tests/ -v
```

### 9.2 Sadece Watchdog Testleri
```bash
pytest tests/test_watchdog.py -v
```

### 9.3 Sadece Schema Testleri
```bash
pytest tests/test_schemas.py -v
```

### 9.4 Coverage Raporu
```bash
pytest tests/ -v --cov=. --cov-report=html
open htmlcov/index.html
```

---
  
## 🔍 TEST 10: Veritabanı Sorguları

### 10.1 Toplam Event Sayısı
```bash
docker exec -it game_telemetry_db psql -U telemetry -d game_telemetry -c "SELECT COUNT(*) FROM events_raw;"
```

### 10.2 Event Dağılımı
```bash
docker exec -it game_telemetry_db psql -U telemetry -d game_telemetry -c "SELECT event_name, COUNT(*) FROM events_raw GROUP BY event_name;"
```

### 10.3 Şüpheli User Sayısı
```bash
docker exec -it game_telemetry_db psql -U telemetry -d game_telemetry -c "SELECT COUNT(DISTINCT user_id) FROM events_raw WHERE is_suspicious = TRUE;"
```

### 10.4 Toplam Gelir
```bash
docker exec -it game_telemetry_db psql -U telemetry -d game_telemetry -c "SELECT SUM((payload->>'amount')::numeric) as total_revenue FROM events_raw WHERE event_name = 'purchase';"
```

### 10.5 GIN Index Kullanımını Test Et
```bash
docker exec -it game_telemetry_db psql -U telemetry -d game_telemetry -c "EXPLAIN ANALYZE SELECT * FROM events_raw WHERE payload @> '{\"level_id\": 1}';"
```

---

## ✅ Test Checklist

| Test | Durum |
|------|-------|
| API Health Check | ⬜ |
| Normal Event Gönderme | ⬜ |
| Speedhack Tespiti | ⬜ |
| Whale Fraud Tespiti | ⬜ |
| Data Generator | ⬜ |
| ETL Pipeline | ⬜ |
| Dashboard Görünümü | ⬜ |
| MCP Server Bağlantısı | ⬜ |
| Unit Tests | ⬜ |
| Veritabanı Sorguları | ⬜ |

---

## 🛠️ Sorun Giderme

### API çalışmıyor
```bash
# Port kullanımda mı?
lsof -i :8000

# Uvicorn'u yeniden başlat
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

### Database bağlantı hatası
```bash
# Docker çalışıyor mu?
docker ps

# Container'ı yeniden başlat
docker-compose down && docker-compose up -d
```

### Import hatası
```bash
# venv aktif mi?
which python  # .venv içinde olmalı

# Paketleri yeniden yükle
pip install -r requirements.txt
```

---

**İyi testler! 🚀**
