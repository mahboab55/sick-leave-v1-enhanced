"""
وحدة توليد رموز QR (Barcode) للتقارير
"""
import os
import qrcode
from io import BytesIO
from PIL import Image


def generate_qr_code(data, size=10, border=2):
    """
    توليد رمز QR (باركود) من البيانات المعطاة
    
    المعاملات:
        data (str): البيانات المراد تحويلها إلى QR Code
        size (int): حجم الصورة (الافتراضي: 10)
        border (int): حجم الحد الأبيض حول الصورة (الافتراضي: 2)
    
    المخرجات:
        Image: صورة PIL تحتوي على رمز QR
    """
    try:
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=size,
            border=border,
        )
        qr.add_data(data)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        return img
    except Exception as e:
        raise Exception(f"خطأ في توليد رمز QR: {str(e)}")


def save_qr_code(data, output_path):
    """
    حفظ رمز QR في ملف صورة
    
    المعاملات:
        data (str): البيانات المراد تحويلها إلى QR Code
        output_path (str): مسار الملف للحفظ
    
    المخرجات:
        bool: True إذا تم الحفظ بنجاح
    """
    try:
        img = generate_qr_code(data)
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        img.save(output_path)
        return True
    except Exception as e:
        raise Exception(f"خطأ في حفظ رمز QR: {str(e)}")


def get_qr_code_bytes(data):
    """
    الحصول على رمز QR كبيانات ثنائية (Bytes)
    
    المعاملات:
        data (str): البيانات المراد تحويلها إلى QR Code
    
    المخرجات:
        BytesIO: بيانات الصورة بصيغة BytesIO
    """
    try:
        img = generate_qr_code(data)
        img_bytes = BytesIO()
        img.save(img_bytes, format='PNG')
        img_bytes.seek(0)
        return img_bytes
    except Exception as e:
        raise Exception(f"خطأ في الحصول على بيانات رمز QR: {str(e)}")
