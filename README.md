# TCMS

Hệ thống quản lý trung tâm dạy thêm. Website và ứng dụng desktop dùng chung API FastAPI và cơ sở dữ liệu SQL Server theo kiến trúc modular monolith.

## Bắt đầu tại workspace

Mở PowerShell tại thư mục chứa mã nguồn và kiểm tra Git, Docker Engine và Compose.

```powershell
git status --short --branch
git branch --show-current
docker version
docker compose version
```

Docker Compose chạy FastAPI, gateway HTTP và SQL Server cho DEV/TEST. Backend dùng `pip` với `requirements.txt` tại gốc khi dependency được xác minh. Frontend dùng React, TypeScript và Vite.

## Cấu trúc repo

| Thư mục | Nội dung |
| --- | --- |
| `backend/` | FastAPI, migration Alembic và kiểm thử backend |
| `frontend/` | Giao diện React, TypeScript và Vite |
| `desktop/` | Ứng dụng desktop dùng chung API |
| `deploy/` | Cấu hình triển khai |
| `scripts/` | Script vận hành và migration dữ liệu |
| `docs/` | Tài liệu triển khai và quyết định kỹ thuật |

## Cấu hình DEV và TEST

`.env.example` là mẫu tên biến cho DEV. Dùng các tệp cấu hình cục bộ riêng như `.env.dev` và `.env.test` khi khởi chạy Compose. DEV dùng project `tcms-dev`, database `TCMS_DEV`. TEST dùng project `tcms-test`, database `TCMS_TEST`. Mỗi môi trường dùng network, volume và thông tin đăng nhập riêng.

Chỉ dùng dữ liệu giả trong DEV/TEST. Giữ mật khẩu, khóa riêng, dữ liệu nguồn Excel, bản sao lưu và dữ liệu trong volume ngoài Git. Chỉ mount thư mục repo đã được duyệt trong Compose.

## Quy ước Git

- Dùng nhánh `codex/<mã-task>-<mô-tả>` cho công việc của agent, ví dụ `codex/b01-01-foundation`.
- Đặt thông điệp commit theo dạng `type: mô tả (Bxx-yy)` để truy vết trong backlog.
- Kiểm tra `git diff --cached --check` và danh sách tệp staged trước khi commit.

## Chạy môi trường DEV

Chạy các lệnh từ thư mục gốc. Tạo `.env.dev` và `.env.test` từ `.env.example`, rồi điền mật khẩu riêng cho từng môi trường và vai trò SQL Server. Giữ các tệp này ở máy DEV/TEST. Đọc điều khoản SQL Server trước khi đặt `MSSQL_ACCEPT_EULA=Y`. Nếu vừa cài Docker, mở PowerShell mới để tải lại PATH.

```powershell
docker compose --env-file .env.dev -f compose.yaml -f compose.dev.yaml config --quiet
docker compose --env-file .env.dev -f compose.yaml -f compose.dev.yaml build backend frontend
docker compose --env-file .env.dev -f compose.yaml -f compose.dev.yaml up --detach --wait db
docker compose --env-file .env.dev -f compose.yaml -f compose.dev.yaml run --rm --no-deps db-provision
docker compose --env-file .env.dev -f compose.yaml -f compose.dev.yaml run --rm --no-deps db-admin
docker compose --env-file .env.dev -f compose.yaml -f compose.dev.yaml run --rm --no-deps db-provision
docker compose --env-file .env.dev -f compose.yaml -f compose.dev.yaml up --detach --no-build
Invoke-RestMethod 'http://127.0.0.1:5173/health/live'
Invoke-RestMethod 'http://127.0.0.1:5173/health/ready'
```

Gateway DEV bind `127.0.0.1:5173` theo mặc định. Backend và SQL Server chỉ truy cập qua mạng Compose. `/health/live` kiểm tra tiến trình. `/health/ready` xác minh kết nối ODBC, danh tính database và phiên bản schema. Kết nối DEV/TEST mã hóa và chấp nhận chứng chỉ tự ký trong mạng Compose cô lập. Mẫu PROD yêu cầu xác minh chứng chỉ và các image đã duyệt. PROD sẽ cấu hình TLS khi tới mốc triển khai.

Để kiểm tra TEST, thay `.env.dev` và `compose.dev.yaml` bằng `.env.test` và `compose.test.yaml`. TEST không publish cổng. Lệnh kiểm thử hợp đồng SQL dưới đây tạo dữ liệu kỹ thuật giả trong database riêng.

```powershell
docker compose --env-file .env.test -f compose.yaml -f compose.test.yaml run --rm --no-deps db-admin python -m scripts.db.smoke contracts
docker compose --env-file .env.test -f compose.yaml -f compose.test.yaml stop
```

`db-provision` dùng tài khoản bootstrap để tạo database và tài khoản riêng. Chạy lại sau migration đầu tiên để cấp tài khoản runtime quyền SELECT trên `dbo.alembic_version`. Giữ lại `.env.dev` và `.env.test` khi dùng lại volume vì mật khẩu đã lưu trong SQL Server. Dừng bằng `stop` để giữ volume.

## Migration nền B01-04

Revision `0001_baseline` tạo `dbo.users`, `dbo.teachers` và `dbo.audit_events` theo ERD 06. `dbo.alembic_version` lưu revision đã áp dụng. Migration chạy one-shot với tài khoản riêng trên DEV/TEST và khóa giao dịch để tránh hai lượt thay đổi schema đồng thời. Backend chỉ đọc revision khi kiểm tra readiness.

```powershell
$tcmsTest = @('--env-file', '.env.test', '-f', 'compose.yaml', '-f', 'compose.test.yaml')
docker compose @tcmsTest run --rm --no-deps db-admin python -m scripts.db.migrate sql
docker compose @tcmsTest run --rm --no-deps db-admin python -m scripts.db.migrate current
docker compose @tcmsTest run --rm --no-deps db-admin python -m scripts.db.migrate seed
docker compose @tcmsTest run --rm --no-deps db-admin python -m scripts.db.verify_baseline
```

`sql` in DDL để review. `current` đọc revision. `seed` là tùy chọn và tạo một hồ sơ giáo viên giả cùng audit event, không có tài khoản đăng nhập. `verify_baseline` kiểm tra migration trên TEST, dùng seed giả có sẵn và rollback các bản ghi kiểm thử bổ sung.

Nếu migration lỗi, giữ volume và kiểm tra `current` cùng trạng thái readiness. Sau khi xác định nguyên nhân, chạy lại `upgrade` nếu giao dịch trước đã rollback. Nếu schema đã commit nhưng cần phục hồi, dùng migration sửa tiếp hoặc bản sao lưu đã kiểm chứng trên database riêng theo phê duyệt của người vận hành. Baseline từ chối downgrade vì thao tác này sẽ xóa dữ liệu trong ba bảng.

## Nền API và kiểm thử backend

- `GET /api/v1` trả phiên bản API. Các router nghiệp vụ sẽ dùng tiền tố `/api/v1`.
- `GET /openapi.json` trả OpenAPI được sinh từ FastAPI. Gateway DEV chuyển tiếp cả OpenAPI, API và health.
- Backend tạo `X-Request-ID` và dùng cùng mã trong `error.request_id`. Theo API Specification mục 4, lỗi JSON có `error.code`, `error.message` và object `error.details`. Lỗi `422 VALIDATION_ERROR` dùng `error.details.fields` với tên trường do API khai báo và thông báo tiếng Việt. JSON sai cú pháp trả HTTP 400. Readiness chưa sẵn sàng trả `503 SERVICE_UNAVAILABLE`. Log truy cập ghi mã request và HTTP status.
- Backend dùng một phiên SQLAlchemy mới cho mỗi request cần database. Phiên đóng và rollback giao dịch còn mở khi request kết thúc. Readiness kiểm tra bảng nhận diện môi trường trong SQL Server.

Thuộc tính cấu hình database được kiểm tra khi tạo kết nối. `/health/live` vẫn hoạt động khi SQL Server chưa sẵn sàng.

### Chạy pytest trên TEST

Chuẩn bị `.env.test` như ở trên rồi chạy:

```powershell
docker compose --env-file .env.test -f compose.yaml -f compose.test.yaml build backend backend-tests
docker compose --env-file .env.test -f compose.yaml -f compose.test.yaml up --detach --wait db
docker compose --env-file .env.test -f compose.yaml -f compose.test.yaml run --rm --no-deps db-provision
docker compose --env-file .env.test -f compose.yaml -f compose.test.yaml run --rm --no-deps db-admin
docker compose --env-file .env.test -f compose.yaml -f compose.test.yaml run --rm --no-deps db-provision
docker compose --env-file .env.test -f compose.yaml -f compose.test.yaml run --rm --no-deps backend-tests
docker compose --env-file .env.test -f compose.yaml -f compose.test.yaml stop
```

`requirements-test.txt` ghim thư viện kiểm thử. Image chạy DEV/PROD dùng stage `final` và chỉ cài `requirements.txt`.

## Frontend shell B01-05

Bản build React được phục vụ tại [http://127.0.0.1:5173/dashboard](http://127.0.0.1:5173/dashboard) sau khi khởi động DEV. Nginx phục vụ static assets và chuyển tiếp `/api`, `/health` và `/openapi.json` qua cùng origin. Shell gọi `/api/v1` và `/health/ready` để hiển thị trạng thái kết nối. Lịch ở mốc này là bố cục điều hướng theo tuần. Dữ liệu buổi học được tích hợp trong B04-03.

Mode Vite tùy chọn dùng cổng riêng, vẫn proxy API cùng origin qua mạng Compose:

```powershell
$tcmsDev = @('--env-file', '.env.dev', '-f', 'compose.yaml', '-f', 'compose.dev.yaml')
docker compose @tcmsDev --profile vite up --detach --build frontend-vite
# http://127.0.0.1:5174/dashboard
docker compose @tcmsDev --profile vite stop frontend-vite
```

Chuẩn bị SQL Server TEST và chạy migration theo mục trên, rồi chạy Playwright với API thật:

```powershell
$tcmsTest = @('--env-file', '.env.test', '-f', 'compose.yaml', '-f', 'compose.test.yaml')
docker compose @tcmsTest build frontend frontend-tests
docker compose @tcmsTest up --detach --no-build backend frontend
docker compose @tcmsTest run --rm --no-deps frontend-tests
docker compose @tcmsTest stop
```

Build dùng Node 24, `npm ci` từ `frontend/package-lock.json`, TypeScript strict và `vite build`. Stage Nginx chỉ chứa bundle và font đã đóng gói. Playwright và Chromium chạy trong image TEST riêng.

## CI và kiểm thử liên tục B09-01

Sau khi chấp nhận điều khoản của SQL Server Developer cho TEST, chạy pipeline từ thư mục gốc với Python 3 và Docker Compose v2.24.4 trở lên.

```powershell
python scripts/ci/run.py --accept-sql-server-eula
```

Lệnh tự cấp mật khẩu tạm và tạo project `tcms-ci-*` với SQL Server TEST mới. Pipeline kiểm tra Ruff, pip, build frontend từ lockfile, Alembic, pytest và Playwright trên gateway thật. Dữ liệu SQL CI nằm trong container riêng. Sau mỗi lượt, pipeline dọn container và network của project CI. Báo cáo `summary.json`, `pytest.xml` và `playwright.xml` nằm ở `test-results/ci/<project>/`. Mã thoát khác 0 báo lỗi pipeline. Nếu một bước chuẩn bị thất bại thì các test phụ thuộc chưa chạy và báo cáo tóm tắt ghi bước thất bại.

### Kích hoạt trên GitHub

Trong repo đích được phê duyệt, đặt biến Actions `TCMS_CI_ACCEPT_SQL_SERVER_EULA` thành `Y` sau khi chấp nhận điều khoản cho runner TEST. Workflow chạy khi mở PR, đẩy lên `main` hoặc đẩy tag `v*`. Job `TCMS CI` tải báo cáo lên kể cả khi test thất bại. Bật required status check `TCMS CI` trên nhánh mặc định và kiểm tra rằng một PR có test lỗi bị chặn merge.

Khi bổ sung workflow phát hành ở mốc tương ứng, gọi `./.github/workflows/ci.yml` qua `workflow_call` và đặt bước phát hành phụ thuộc job CI qua `needs`. Phát hành thủ công cần kiểm tra kết quả CI xanh của đúng commit hoặc tag. Workflow B09-01 chỉ chạy kiểm thử, với quyền đọc repository.

[Điều khoản và hướng dẫn SQL Server container](https://learn.microsoft.com/en-us/sql/linux/quickstart-install-connect-docker?view=sql-server-ver17) · [Required status checks trên GitHub](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches#require-status-checks-before-merging)
