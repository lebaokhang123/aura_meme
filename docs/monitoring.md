# Monitoring AuraMeme

D05 là Compose overlay cho stack local/QA trên Linux Docker. Nó dùng Prometheus, Node Exporter và PostgreSQL Exporter. Probe HTTP kiểm liveness/readiness bằng tên service nội bộ. Mỗi ứng dụng backend giữ một worker để counter và histogram có ngữ nghĩa nhất quán.

- Prometheus mặc định ở `http://127.0.0.1:19090`. Dùng SSH tunnel nếu truy cập từ máy khác. Exporter và FastAPI scrape chỉ ở mạng Docker. Nginx từ chối `/metrics`.
- FastAPI sinh request ID, trả trong `X-Request-ID` và dùng chung trong JSON lỗi. Access log chỉ ghi tên event, ID do server sinh, method đã chuẩn hóa, route template, mã trạng thái và độ trễ.
- Prometheus lưu request rate, tỷ lệ 5xx và histogram để truy vấn p95. Labels có tập giá trị giới hạn. PostgreSQL Exporter chỉ lưu `pg_up` và dùng role đăng nhập kỹ thuật tối thiểu. `up` thể hiện scrape. Probe frontend/backend kiểm endpoint thực tế.
- Node Exporter đọc Linux `/proc` read-only cho CPU, RAM, boot time và disk I/O. Trên Docker Desktop, đó là Linux VM của Docker. Dung lượng filesystem được đo tại volume media/catalog. Stack dùng health endpoints để theo dõi dịch vụ, cùng healthcheck Compose để điều phối startup.
- Prometheus giữ tối đa 3 ngày hoặc ngưỡng retention 256 MB. Dung lượng WAL/head vẫn có thể phát sinh. Compose đặt giới hạn CPU, RAM và log rotation cho các service giám sát. Prometheus dùng named volume.

## Phiên bản và chuỗi cung ứng

Prometheus pin bản build chính thức của upstream từ nhánh main tại revision abe91c0c81c627d45b3dba0b0ac70124561fb99a. Build này có x/net v0.63.0, xử lý [CVE-2026-78661](https://pkg.go.dev/vuln/GO-2026-6860) còn trong release 3.16.0. Khi có release ổn định đã vá, đối chiếu digest rồi chạy lại Trivy và smoke.

## Grafana đang cách ly

Grafana 13.3.2 chứa OpenFGA 1.18.3 bị [CVE-2026-137181](https://github.com/openfga/openfga/security/advisories/GHSA-637h-v79h-mvqf). Compose giữ cấu hình cũ dưới `x-grafana-quarantined` và không đăng ký service Grafana. Dockerfile lưu dưới `monitoring/grafana/Dockerfile.quarantined`, cùng datasource và dashboard. CI quét và phát hành SBOM cho mọi image đang hoạt động.

Nếu một project monitoring cũ còn chạy Grafana, xác minh container bằng label project/service, rồi dùng `docker update --restart=no <container>` và `docker stop <container>`. Giữ nguyên volume. Chỉ phục hồi service sau khi pin bản stable đã vá, Trivy đạt gate và kiểm provisioning, loopback và persistence.

## Kiểm thử trên PC

Từ repo root, build các tag backend, frontend local và PostgreSQL đang dùng trong workflow. Lệnh sau tự tạo project, secrets và volume mới. Nó kiểm tra cấu hình, role quyền tối thiểu, traffic tổng hợp, bảo vệ metrics, persistence và outage. Sau cùng chỉ dọn project disposable.

```bash
bash .github/scripts/monitoring-smoke.sh
```

## Khởi động một project local riêng

Chuẩn bị `.env` đúng hướng dẫn Docker local, dùng cổng ứng dụng còn trống và một thư mục secret ngoài Git. Thư mục cha mode 0700. File secret mode 0444 để các UID non-root khác nhau đọc bản mount chỉ đọc. Tạo mỗi file bằng `openssl rand -hex 32`.

```bash
export AURAMEME_MONITOR_SECRETS_DIR=/absolute/private/path
export AURAMEME_HTTP_PORT=18085
# Tạo metrics_token và postgres_monitor_password trong thư mục private.
dc() { docker compose -p aurameme-monitor-local -f compose.yaml -f compose.monitoring.yaml "$@"; }
dc up -d --build --wait db
export AURAMEME_MONITOR_DB_PASSWORD="$(cat "$AURAMEME_MONITOR_SECRETS_DIR/postgres_monitor_password")"
docker exec -i -e AURAMEME_MONITOR_DB_PASSWORD "$(dc ps -q db)" \
  psql -qX -v ON_ERROR_STOP=1 -U postgres -d aurameme_qa < monitoring/postgres-role.sql
unset AURAMEME_MONITOR_DB_PASSWORD
dc up -d --build
```

SQL tạo role một lần trên QA cluster đã xác định. Role chỉ cần CONNECT, với transaction mặc định read-only, statement timeout 2 giây và tối đa hai kết nối. Giữ nguyên database HP khi diễn tập.

## Triage

| Cảnh báo | Kiểm tra đầu tiên |
| --- | --- |
| ServiceDown | Kiểm `up`, `aurameme_service_healthy` và health của service trong Compose. |
| DatabaseUnavailable | Kiểm `pg_up`, PostgreSQL readiness và quyền CONNECT của exporter. |
| Http5xxHigh | Đọc request log theo route template và request ID. Đối chiếu readiness và uptime. |
| HttpLatencyHigh | So sánh p95 với request rate, RAM và CPU. |
| DiskLow | So sánh dung lượng trống volume media/catalog với lượng dữ liệu sử dụng. |
| MemoryHigh | Kiểm `MemAvailable` Linux và snapshot tài nguyên của từng container. |

Các ngưỡng ban đầu dùng để vận hành single-VM. HTTP 5xx trên 5% hoặc p95 trên 500 ms được đánh giá khi cửa sổ 5 phút có ít nhất 10 request. Prometheus giữ trạng thái cảnh báo qua UI/API trong phạm vi mạng nội bộ. CI kiểm luật bằng promtool, quét cả image giám sát và xuất SBOM.