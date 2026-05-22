"""
Data Validator Module
التحقق من صحة البيانات والصور قبل الحفظ في قاعدة البيانات
"""

import os
import re
from datetime import datetime
from PIL import Image
from werkzeug.utils import secure_filename


class DataValidator:
    """فئة للتحقق من صحة البيانات"""

    # الامتدادات المسموحة
    ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
    MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB
    MAX_IMAGE_DIMENSIONS = (4000, 4000)  # الحد الأقصى للأبعاد

    @staticmethod
    def validate_text_field(value, field_name, min_length=1, max_length=255):
        """التحقق من حقول النصوص"""
        if not value:
            return None, f"{field_name} مطلوب"
        
        value = str(value).strip()
        
        if len(value) < min_length:
            return None, f"{field_name} يجب أن يكون على الأقل {min_length} أحرف"
        
        if len(value) > max_length:
            return None, f"{field_name} يجب ألا يتجاوز {max_length} أحرف"
        
        return value, None

    @staticmethod
    def validate_id_number(id_number):
        """التحقق من صيغة رقم الهوية"""
        if not id_number:
            return None, "رقم الهوية مطلوب"
        
        id_number = str(id_number).strip()
        
        # التحقق من أن يكون رقماً بطول 9-10 أرقام
        if not re.match(r'^\d{9,10}$', id_number):
            return None, "رقم الهوية يجب أن يكون 9-10 أرقام"
        
        return id_number, None

    @staticmethod
    def validate_date(date_str, date_format="%d-%m-%Y"):
        """التحقق من صيغة التاريخ"""
        if not date_str:
            return None, "التاريخ مطلوب"
        
        try:
            datetime.strptime(str(date_str).strip(), date_format)
            return date_str.strip(), None
        except ValueError:
            return None, f"صيغة التاريخ غير صحيحة. استخدم الصيغة: {date_format}"

    @staticmethod
    def validate_image_file(file_obj, filename):
        """التحقق من صحة ملف الصورة"""
        if not file_obj or not filename:
            return None, None

        # التحقق من الامتداد
        file_ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
        if file_ext not in DataValidator.ALLOWED_IMAGE_EXTENSIONS:
            return None, f"نوع الملف غير مسموح. الأنواع المسموحة: {', '.join(DataValidator.ALLOWED_IMAGE_EXTENSIONS)}"

        # التحقق من حجم الملف
        file_obj.seek(0, os.SEEK_END)
        file_size = file_obj.tell()
        file_obj.seek(0)

        if file_size > DataValidator.MAX_IMAGE_SIZE:
            return None, f"حجم الصورة يجب ألا يتجاوز {DataValidator.MAX_IMAGE_SIZE // (1024 * 1024)} MB"

        # التحقق من أن الملف صورة حقيقية
        try:
            img = Image.open(file_obj)
            img.verify()
            file_obj.seek(0)

            # التحقق من أبعاد الصورة
            img = Image.open(file_obj)
            width, height = img.size
            
            if width > DataValidator.MAX_IMAGE_DIMENSIONS[0] or height > DataValidator.MAX_IMAGE_DIMENSIONS[1]:
                return None, f"أبعاد الصورة كبيرة جداً. الحد الأقصى: {DataValidator.MAX_IMAGE_DIMENSIONS[0]}x{DataValidator.MAX_IMAGE_DIMENSIONS[1]}"
            
            file_obj.seek(0)
            return True, None
        except Exception as e:
            return None, f"الملف المرفوع ليس صورة صحيحة: {str(e)}"

    @staticmethod
    def validate_form_data(form_data):
        """التحقق الشامل من بيانات النموذج"""
        errors = {}

        # التحقق من الحقول المطلوبة
        required_fields = {
            'name': 'اسم المريض',
            'id_number': 'رقم الهوية',
            'employer': 'جهة العمل',
            'medical_file_number': 'عدد الأيام',
            'hospital_name': 'اسم المستشفى',
            'physician_name': 'اسم الطبيب',
        }

        for field, label in required_fields.items():
            if field not in form_data or not form_data[field]:
                errors[field] = f"{label} مطلوب"

        # التحقق من رقم الهوية
        if 'id_number' in form_data and form_data['id_number']:
            value, error = DataValidator.validate_id_number(form_data['id_number'])
            if error:
                errors['id_number'] = error

        # التحقق من التواريخ
        date_fields = ['admission_date', 'discharge_date', 'issue_date']
        for field in date_fields:
            if field in form_data and form_data[field]:
                value, error = DataValidator.validate_date(form_data[field])
                if error:
                    errors[field] = error

        # التحقق من أن تاريخ الخروج بعد تاريخ الدخول
        if 'admission_date' in form_data and 'discharge_date' in form_data:
            if form_data['admission_date'] and form_data['discharge_date']:
                try:
                    admission = datetime.strptime(form_data['admission_date'], "%d-%m-%Y")
                    discharge = datetime.strptime(form_data['discharge_date'], "%d-%m-%Y")
                    if discharge < admission:
                        errors['discharge_date'] = "تاريخ الخروج يجب أن يكون بعد تاريخ الدخول"
                except ValueError:
                    pass

        return errors if errors else None

    @staticmethod
    def sanitize_filename(filename):
        """تنظيف اسم الملف"""
        return secure_filename(filename)

    @staticmethod
    def validate_email(email):
        """التحقق من صيغة البريد الإلكتروني"""
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(email_pattern, email))


class ImageProcessor:
    """فئة لمعالجة الصور"""

    @staticmethod
    def optimize_image(image_path, max_width=1920, max_height=1440, quality=85):
        """تحسين الصورة بتقليل الحجم والجودة"""
        try:
            img = Image.open(image_path)
            
            # تحويل الصورة إلى RGB إذا كانت RGBA
            if img.mode in ('RGBA', 'LA', 'P'):
                rgb_img = Image.new('RGB', img.size, (255, 255, 255))
                rgb_img.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                img = rgb_img

            # تقليل حجم الصورة
            img.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)

            # حفظ الصورة المحسّنة
            img.save(image_path, 'JPEG', quality=quality, optimize=True)
            return True, None
        except Exception as e:
            return False, f"خطأ في معالجة الصورة: {str(e)}"

    @staticmethod
    def create_thumbnail(image_path, thumbnail_path, size=(200, 200)):
        """إنشاء صورة مصغرة"""
        try:
            img = Image.open(image_path)
            img.thumbnail(size, Image.Resampling.LANCZOS)
            img.save(thumbnail_path, 'JPEG', quality=85)
            return True, None
        except Exception as e:
            return False, f"خطأ في إنشاء الصورة المصغرة: {str(e)}"
