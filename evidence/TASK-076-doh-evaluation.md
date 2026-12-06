# Biên bản TASK-076 — Đánh giá DNS over HTTPS (DoH)

- Trạng thái: Done — chủ dự án duyệt phạm vi A.
- Ngày rà soát: 2026-12-06.
- Người rà soát: Codex.
- Người duyệt phạm vi: Chủ dự án, 2026-12-06.
- Nguồn: TASK-074 corpus và TASK-075 per-domain report.

## Endpoint mẫu hiện có

Các mục `DOH_ENDPOINT_SIMULATION` trong `catalogs/task074_safe_domain_corpus.json` là hostname `.example` tổng hợp. Kết quả TASK-075 trong `evidence/TASK-075-domain-results.json` ghi nhận:

| Fixture | Hành động mong đợi | Hành động thực tế | DNS RCODE | Chuyển tiếp upstream giả |
| --- | --- | --- | ---: | --- |
| `doh-endpoint-01.example` | block | block | 5 / REFUSED | Không |
| `doh-endpoint-02.example` | block | block | 5 / REFUSED | Không |
| `doh-endpoint-03.example` | block | block | 5 / REFUSED | Không |
| `doh-endpoint-04.example` | block | block | 5 / REFUSED | Không |
| `doh-endpoint-05.example` | block | block | 5 / REFUSED | Không |

## Giới hạn

Đây là kiểm tra DNS hostname qua proxy UDP với mock upstream loopback. Nó không kết nối tới endpoint DoH thật, không gửi HTTPS/QUIC, không xác định client đang dùng DoH, và không kiểm tra khả năng chặn DoH ở Windows/trình duyệt. Không được diễn giải 5/5 fixture thành “DoH đã bị phát hiện/chặn”.

Chủ dự án chọn phương án A: chỉ ghi nhận năm fixture tổng hợp và giới hạn rõ ràng; không thử endpoint DoH thật. TASK-076 hoàn tất trong phạm vi đề xuất/phụ lục này. Muốn kiểm tra client hoặc endpoint thật cần một task/lab riêng cùng danh sách và tiêu chí được duyệt.
