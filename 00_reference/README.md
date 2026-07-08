# 00_reference

`00_reference` là khu tài liệu tham chiếu kỹ thuật cho workspace DesignBuilder / EnergyPlus.

Script runtime không đọc dữ liệu trực tiếp từ thư mục này để chạy case. Khi tạo hoặc sửa script, đọc tài liệu ở đây trước để chọn đúng hook, đúng output, đúng cách patch IDF và đúng cách kiểm tra kết quả.

## Tài liệu hiện có

| File | Dùng khi nào |
| --- | --- |
| `DesignBuilder_Data_Workspace2_Scripts.md` | Tài liệu mới nhất về vai trò Workspace 2, các stage `before_energy_idf_generation`, `before_energy_simulation`, `after_energy_simulation`, danh mục biến và QA. |
| `DB_Scripting_Workspace_Guide_Compact.md` | Đọc để hiểu workspace, registry, mapping, manifest, validation, output và KPI. |
| `DB_Scripting_Workspace_Guide_Compact.docx` | Bản Word của tài liệu compact. |
| `DesignBuilder_Script_Data_Control_Knowledge_Base.md` | Đọc trước khi tạo hoặc sửa Python hook, engine script, output request, EMS hoặc logic đọc KPI. |
| `DesignBuilder_Script_Data_Control_Reference_Report.docx` | Bản report tham chiếu để đọc bằng Word khi cần tổng quan đầy đủ. |
| `DesignBuilder_Data_Workspace2_Scripts.docx` | Bản Word của tài liệu Workspace 2. |
| `notes/DB_Workspace_Final.md` | Tài liệu mô tả cấu trúc workspace và quy tắc vận hành. |
| `notes/DB_Workspace_Final.docx` | Bản Word của tài liệu cấu trúc workspace. |

## Thứ tự đọc khuyến nghị

1. Đọc `DesignBuilder_Data_Workspace2_Scripts.md` để xác định đúng stage cho từng nhóm biến/data.
2. Đọc `DB_Scripting_Workspace_Guide_Compact.md` để nắm luồng workspace, registry, mapping, manifest, validation, output và KPI.
3. Nếu sửa hook trong `06_scripts/db_python_hooks/`, đọc thêm `DesignBuilder_Script_Data_Control_Knowledge_Base.md`.
4. Nếu thêm output hoặc KPI, đọc phần output attributes, EnergyPlus output objects, `.rdd/.mdd/.edd` discovery và validation.
5. Nếu thêm model mới, đọc `notes/DB_Workspace_Final.md`, sau đó tạo registry, model folder, mapping model và case matrix.

## Kết luận áp dụng cho workspace hiện tại

- `before_energy_idf_generation` chỉ nên giữ các tác động DesignBuilder API đã xác nhận: output flags, attribute zone/building, schedule/profile/table nếu đã probe an toàn.
- `before_energy_simulation` là stage chính để patch IDF cho schedules, output requests, setpoint/load fallback, IAQ/contaminant, EMS và object EnergyPlus chi tiết.
- `after_energy_simulation` đọc/copy `eplusout.*`, tính KPI, kiểm tra lỗi và ghi output riêng theo case.
- Với surface construction, chỉ apply sau khi probe match được target surfaces và đọc lại được giá trị đã ghi.

## Không nên đặt ở đây

- File nguồn chạy thật.
- File IDF đang chạy hoặc kết quả simulation.
- Script runtime chính.
- Mapping riêng của một model.
- File tạm sinh ra trong quá trình chạy.

