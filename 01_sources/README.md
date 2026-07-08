# 01_sources

`01_sources` là nơi lưu dữ liệu nguồn thô trước khi được chuẩn hóa hoặc đưa vào quy trình chạy workspace.

Nếu cần biết chi tiết một thư mục con trong `01_sources`, hãy mở thư mục con đó và đọc `README.md` bên trong nếu có.

## Thư mục con hiện tại

| Thư mục | Chức năng |
| --- | --- |
| `designbuilder_input/` | Lưu file đầu vào gốc từ DesignBuilder, ví dụ IDF xuất ra hoặc file hỗ trợ nhập lại vào DesignBuilder. |
| `excel/` | Lưu file Excel nguồn. Hiện có `DB_Apartment_C_SAMPLE_1BR_S0_data.xlsx` và `DB_CAN_HO_A_SCRIPT.xlsx`. |
| `idf/` | Lưu file IDF nguồn trước khi đưa vào `05_models/` hoặc dùng làm dữ liệu tham chiếu. |
| `json/` | Lưu file JSON nguồn nếu có. |
| `weather_reference/` | Lưu file thời tiết hoặc tài liệu thời tiết tham chiếu, ví dụ EPW/DDY nếu cần. |

## Nguồn đang dùng

| Nguồn | Dataset/model liên quan |
| --- | --- |
| `excel/DB_Apartment_C_SAMPLE_1BR_S0_data.xlsx` | `dataset_apartment_c_sample`, `model_Apartment_C` |
| `excel/DB_CAN_HO_A_SCRIPT.xlsx` | `designbuilder_social_housing_hanoi_input_control`, `model_CAN_HO_A` |
| `designbuilder_input/CAN HO A_SCRIPT.idf` | Nguồn IDF cho `model_CAN_HO_A` |
| `designbuilder_input/CAN HO A_SCRIPT_SIMULATION_NODATA.idf` | Nguồn IDF hỗ trợ cho `model_CAN_HO_A` |

## Nên đặt ở đây

- File Excel gốc.
- File IDF gốc mới nhận.
- File JSON gốc.
- File DSB hoặc dữ liệu xuất từ DesignBuilder.
- File thời tiết tham chiếu.

## Không nên đặt ở đây

- Dữ liệu đã chuẩn hóa cho script đọc lại nhiều lần. Phần đó nên đặt ở `04_data_library/`.
- IDF gốc đã được chọn làm base của model. Phần đó nên đặt ở `05_models/<model_id>/base/`.
- Kết quả simulation. Phần đó nên đặt ở `07_runs/`.
- Báo cáo cuối cùng. Phần đó nên đặt ở `08_reports/`.

## Luồng dùng thông thường

```text
01_sources/
-> script import hoặc kiểm tra dữ liệu
-> 04_data_library/ hoặc 05_models/
```

