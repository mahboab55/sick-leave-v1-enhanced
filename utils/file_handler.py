"""
File Handler Module - معالج الملفات المتقدم
يتعامل مع تنزيل الملفات بأمان وكفاءة مع معالجة الأخطاء
"""

import os
import shutil
import mimetypes
from pathlib import Path
from datetime import datetime
from functools import wraps
import threading
import logging

# إعداد السجلات
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class FileHandler:
    """فئة للتعامل مع الملفات بأمان"""

    # الامتدادات المسموحة
    ALLOWED_EXTENSIONS = {
        'pdf': 'application/pdf',
        'pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
        'png': 'image/png',
        'jpg': 'image/jpeg',
        'jpeg': 'image/jpeg',
        'gif': 'image/gif',
        'txt': 'text/plain',
        'csv': 'text/csv',
    }

    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB

    @staticmethod
    def is_allowed_file(filename):
        """التحقق من أن الملف مسموح"""
        if not filename or '.' not in filename:
            return False
        ext = filename.rsplit('.', 1)[1].lower()
        return ext in FileHandler.ALLOWED_EXTENSIONS

    @staticmethod
    def get_file_size(filepath):
        """الحصول على حجم الملف بصيغة قابلة للقراءة"""
        try:
            size_bytes = os.path.getsize(filepath)
            for unit in ['B', 'KB', 'MB', 'GB']:
                if size_bytes < 1024:
                    return f"{size_bytes:.2f} {unit}"
                size_bytes /= 1024
            return f"{size_bytes:.2f} TB"
        except Exception as e:
            logger.error(f"خطأ في الحصول على حجم الملف: {e}")
            return "Unknown"

    @staticmethod
    def get_mime_type(filename):
        """الحصول على نوع MIME للملف"""
        ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
        return FileHandler.ALLOWED_EXTENSIONS.get(ext, 'application/octet-stream')

    @staticmethod
    def ensure_directory(directory):
        """التأكد من وجود المجلد"""
        try:
            os.makedirs(directory, exist_ok=True)
            return True
        except Exception as e:
            logger.error(f"خطأ في إنشاء المجلد: {e}")
            return False

    @staticmethod
    def cleanup_old_files(directory, days=7):
        """حذف الملفات القديمة (أكثر من عدد أيام محدد)"""
        try:
            now = datetime.now().timestamp()
            for filename in os.listdir(directory):
                filepath = os.path.join(directory, filename)
                if os.path.isfile(filepath):
                    file_age = now - os.path.getmtime(filepath)
                    if file_age > (days * 86400):  # تحويل الأيام إلى ثوان
                        os.remove(filepath)
                        logger.info(f"تم حذف الملف القديم: {filename}")
        except Exception as e:
            logger.error(f"خطأ في تنظيف الملفات القديمة: {e}")

    @staticmethod
    def validate_file_path(filepath, base_directory):
        """التحقق من أن المسار آمن (منع Path Traversal)"""
        try:
            real_path = os.path.realpath(filepath)
            real_base = os.path.realpath(base_directory)
            return real_path.startswith(real_base)
        except Exception:
            return False

    @staticmethod
    def safe_download(filepath, base_directory):
        """تنزيل آمن للملف مع التحقق من الصحة"""
        try:
            # التحقق من أن المسار آمن
            if not FileHandler.validate_file_path(filepath, base_directory):
                return None, "مسار الملف غير صحيح"

            # التحقق من وجود الملف
            if not os.path.exists(filepath):
                return None, "الملف غير موجود"

            # التحقق من أن المسار يشير إلى ملف وليس مجلد
            if not os.path.isfile(filepath):
                return None, "المسار يشير إلى مجلد وليس ملف"

            # الحصول على معلومات الملف
            file_size = os.path.getsize(filepath)
            if file_size > FileHandler.MAX_FILE_SIZE:
                return None, f"حجم الملف كبير جداً (الحد الأقصى: {FileHandler.get_file_size(FileHandler.MAX_FILE_SIZE)})"

            filename = os.path.basename(filepath)
            mime_type = FileHandler.get_mime_type(filename)

            return {
                'filepath': filepath,
                'filename': filename,
                'mime_type': mime_type,
                'size': FileHandler.get_file_size(filepath),
            }, None

        except Exception as e:
            logger.error(f"خطأ في التحقق من الملف: {e}")
            return None, f"خطأ: {str(e)}"


class BackgroundProcessor:
    """فئة لمعالجة المهام في الخلفية"""

    _threads = []

    @staticmethod
    def process_async(func, *args, **kwargs):
        """تنفيذ دالة في الخلفية بشكل غير متزامن"""
        try:
            thread = threading.Thread(target=func, args=args, kwargs=kwargs, daemon=True)
            thread.start()
            BackgroundProcessor._threads.append(thread)
            logger.info(f"تم بدء معالجة غير متزامنة: {func.__name__}")
            return True
        except Exception as e:
            logger.error(f"خطأ في بدء المعالجة غير المتزامنة: {e}")
            return False

    @staticmethod
    def wait_for_completion(timeout=30):
        """انتظار انتهاء جميع المعالجات"""
        for thread in BackgroundProcessor._threads:
            thread.join(timeout=timeout)
        BackgroundProcessor._threads.clear()

    @staticmethod
    def cleanup_task(filepath, delay=3600):
        """حذف ملف بعد تأخير معين (بالثواني)"""
        def delayed_delete():
            import time
            time.sleep(delay)
            try:
                if os.path.exists(filepath):
                    os.remove(filepath)
                    logger.info(f"تم حذف الملف المؤقت: {filepath}")
            except Exception as e:
                logger.error(f"خطأ في حذف الملف: {e}")

        BackgroundProcessor.process_async(delayed_delete)


class DownloadManager:
    """مدير التنزيلات"""

    def __init__(self, download_folder):
        self.download_folder = download_folder
        FileHandler.ensure_directory(download_folder)

    def prepare_download(self, filename):
        """تحضير الملف للتنزيل"""
        try:
            filepath = os.path.join(self.download_folder, filename)

            # التحقق من الأمان
            result, error = FileHandler.safe_download(filepath, self.download_folder)
            if error:
                return None, error

            # جدولة حذف الملف بعد ساعة
            BackgroundProcessor.cleanup_task(filepath, delay=3600)

            return result, None

        except Exception as e:
            logger.error(f"خطأ في تحضير التنزيل: {e}")
            return None, f"خطأ في تحضير التنزيل: {str(e)}"

    def cleanup_old_downloads(self, days=7):
        """تنظيف التنزيلات القديمة"""
        FileHandler.cleanup_old_files(self.download_folder, days)

    def get_download_stats(self):
        """الحصول على إحصائيات التنزيلات"""
        try:
            total_size = 0
            file_count = 0

            for filename in os.listdir(self.download_folder):
                filepath = os.path.join(self.download_folder, filename)
                if os.path.isfile(filepath):
                    total_size += os.path.getsize(filepath)
                    file_count += 1

            return {
                'file_count': file_count,
                'total_size': FileHandler.get_file_size(total_size),
                'folder': self.download_folder,
            }
        except Exception as e:
            logger.error(f"خطأ في الحصول على إحصائيات التنزيلات: {e}")
            return None


def handle_download_error(func):
    """ديكوريتور لمعالجة أخطاء التنزيل"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except FileNotFoundError:
            logger.error("الملف غير موجود")
            return None, "الملف غير موجود"
        except PermissionError:
            logger.error("لا توجد صلاحيات للوصول إلى الملف")
            return None, "لا توجد صلاحيات للوصول إلى الملف"
        except Exception as e:
            logger.error(f"خطأ غير متوقع: {e}")
            return None, f"خطأ غير متوقع: {str(e)}"
    return wrapper
