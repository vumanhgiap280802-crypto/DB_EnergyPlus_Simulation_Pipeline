# batch_20260505_apartment_c_sample

Batch này là batch mẫu ban đầu cho `model_Apartment_C`.

## Nội dung

| Mục | Giá trị |
| --- | --- |
| Batch ID | `batch_20260505_apartment_c_sample` |
| Model | `model_Apartment_C` |
| Dataset | `dataset_apartment_c_sample` |
| Mapping set | `mapping_set_residential_sample` |
| Case | `SAMPLE_1BR_S0` |
| Run | `run_SAMPLE_1BR_S0` |
| Trạng thái registry | `ready` |

## Vai trò hiện tại

Batch này giữ vai trò sample/đối chiếu cho pipeline ban đầu. Active run hiện tại đã chuyển sang:

```text
batch_CH_A_S0_single_validation / CH_A_2BR_S0
```

Không nên nhầm kết quả của batch sample với kết quả active run mới.

## Luồng sử dụng

Script engine nên đọc `03_registries/batch_registry.csv` và `03_registries/case_registry.csv`, sau đó ghi IDF sinh ra, log và kết quả simulation vào thư mục run tương ứng.

