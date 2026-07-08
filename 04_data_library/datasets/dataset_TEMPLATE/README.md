# dataset_TEMPLATE

Đây là template cho một dataset mới trong `04_data_library/datasets/`.

Khi tạo dataset thật, hãy copy thư mục này, đổi tên theo dataset hoặc case thật, rồi cập nhật:

- `dataset_manifest.json`
- `03_registries/dataset_registry.csv`
- `03_registries/case_registry.csv` nếu dataset đi kèm case mới

## Cấu trúc

```text
dataset_TEMPLATE/
|-- README.md
|-- dataset_manifest.json
|-- source_snapshot/
|   `-- README.md
|-- normalized/
|   `-- README.md
|-- cases/
|   `-- case_matrix_TEMPLATE.csv
`-- validation/
    `-- validation_checklist_TEMPLATE.csv
```

## Cách dùng

1. Copy `dataset_TEMPLATE/` thành thư mục dataset thật.
2. Đổi `dataset_id` trong `dataset_manifest.json`.
3. Đưa bản snapshot của file nguồn vào `source_snapshot/` nếu cần.
4. Đưa dữ liệu chuẩn hóa vào `normalized/`.
5. Đưa danh sách case vào `cases/`.
6. Đưa kết quả kiểm tra dữ liệu vào `validation/`.
7. Đăng ký dataset trong registry trước khi engine/hook đọc.

## Không chạy trực tiếp

Không dùng `dataset_TEMPLATE` làm dataset của active run. Template chỉ là khung bắt đầu để tạo dataset thật.

