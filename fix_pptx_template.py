import os
from pptx import Presentation

def fix_template(path):
    if not os.path.exists(path):
        print(f"Error: File {path} not found.")
        return

    try:
        prs = Presentation(path)
        print(f"Fixing Template (Refined): {path}")
        
        # القاموس الذي نستخدمه في app.py للتبديل
        # سأقوم باستبدال القيم الثابتة بالعلامات المقابلة لها مع مراعاة المسافات
        replacements = {
            "Talal Mansour Hazza Abu Taleb": "[[NAME]]",
            "طلال منصور هزاع ابو طالب": "[[NAME_AR]]",
            "1137695423": "[[NATIONAL_ID]]",
            "PSL00290707099": "[[LEAVE_ID]]",
            "General Physician": "[[POSITION]]",
            "طبيب عام": "[[POSITION_AR]]",
            "Dr. Randa Abdulrahman": "[[DOCTOR]]",
            "د. رندا عبدالرحمن": "[[DOCTOR_AR]]",
            "Dallah Hospitals": "[[EMPLOYER]]",
            "مستشفى دله": "[[EMPLOYER_AR]]",
            "1 day ( [[DATE]] to [[DATE]] )": "[[DURATION_EN]]",
            "1ﻳﻮم": "[[DURATION_AR]]",
            "(1447-11-29 الى 1447-11-29)": "[[HIJRI_DATES]]",
            "2026-05-16": "[[DATE]]",
            "1:07AM - Sunday, 17 May 2026": "[[ISSUE_DATE]]"
        }

        for slide in prs.slides:
            for shape in slide.shapes:
                if hasattr(shape, "text_frame"):
                    for paragraph in shape.text_frame.paragraphs:
                        # دمج كافة الـ runs في نص واحد للبحث والاستبدال الشامل
                        full_text = "".join(run.text for run in paragraph.runs)
                        
                        modified = False
                        for old_val, new_tag in replacements.items():
                            # محاولة المطابقة مع تجاهل المسافات في الأطراف
                            if old_val in full_text or old_val.strip() in full_text:
                                full_text = full_text.replace(old_val, new_tag)
                                # محاولة استبدال النسخة التي بها مسافات زائدة أيضاً
                                full_text = full_text.replace(old_val + " ", new_tag)
                                modified = True
                                print(f"Replaced '{old_val}' with '{new_tag}' in full paragraph text")
                        
                        if modified:
                            # مسح الـ runs الحالية ووضع النص المحدث في أول run
                            if len(paragraph.runs) > 0:
                                paragraph.runs[0].text = full_text
                                for i in range(1, len(paragraph.runs)):
                                    paragraph.runs[i].text = ""

        prs.save(path)
        print("Template fixed and saved successfully.")
    except Exception as e:
        print(f"Error fixing template: {e}")

if __name__ == "__main__":
    fix_template("/home/ubuntu/sick-leave-v1-stable/static/sickleave.pptx")
