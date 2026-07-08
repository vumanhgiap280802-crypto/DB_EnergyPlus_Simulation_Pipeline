# 09_archive

`09_archive` là nơi lưu các file cũ, dữ liệu không còn dùng trong luồng chính hoặc các lần chạy lỗi cần giữ lại để tham khảo.

Nếu cần biết chi tiết một thư mục con trong `09_archive`, hãy mở thư mục con đó và đọc `README.md` bên trong nếu có.

## Thư mục con hiện tại

| Thư mục | Chức năng |
| --- | --- |
| `failed_runs/` | Lưu các lần chạy lỗi nếu cần giữ lại để kiểm tra sau. |
| `old_mappings/` | Lưu mapping cũ không còn dùng trong luồng chính. |
| `old_scripts/` | Lưu script cũ đã được thay thế. |
| `old_sources/` | Lưu dữ liệu nguồn cũ không còn dùng trực tiếp. |

## Nguyên tắc sử dụng

- Chỉ đưa file vào đây khi đã chắc rằng file không còn thuộc luồng chính.
- Không để script đang chạy phụ thuộc vào file trong `09_archive/`.
- Nếu một file cũ vẫn còn cần cho chạy thật, không nên chuyển vào archive.
- Không dùng archive để giấu warning hoặc lỗi chưa xử lý của active run.

## Không nên đặt ở đây

- File đang dùng cho batch hiện tại.
- IDF base đang hoạt động.
- Dataset hoặc mapping set đang được registry tham chiếu.
- Báo cáo cuối cùng còn đang dùng.
- Kết quả active run `batch_CH_A_S0_single_validation/run_CH_A_2BR_S0`.
