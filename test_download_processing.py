"""
اختبار شامل لعمليات التنزيل والمعالجة في الخلفية
Comprehensive Testing for Download and Background Processing
"""

import os
import sys
import tempfile
import time
import json
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils.file_handler import FileHandler, DownloadManager, BackgroundProcessor


class DownloadProcessingTests:
    """فئة لاختبار عمليات التنزيل والمعالجة"""

    def __init__(self):
        self.temp_dir = tempfile.mkdtemp()
        self.results = {
            'passed': 0,
            'failed': 0,
            'tests': []
        }

    def log_test(self, name, passed, message=""):
        """تسجيل نتيجة الاختبار"""
        status = "✓ PASS" if passed else "✗ FAIL"
        self.results['tests'].append(f"{status}: {name} {message}")
        if passed:
            self.results['passed'] += 1
        else:
            self.results['failed'] += 1
        print(f"{status}: {name} {message}")

    def test_file_validation(self):
        """اختبار التحقق من صحة الملفات"""
        print("\n" + "="*80)
        print("🔍 اختبار التحقق من صحة الملفات")
        print("="*80)

        # اختبار الامتدادات المسموحة
        test_files = [
            ("document.pdf", True),
            ("presentation.pptx", True),
            ("image.jpg", True),
            ("image.png", True),
            ("script.exe", False),
            ("virus.bat", False),
            ("archive.zip", False),
        ]

        for filename, should_pass in test_files:
            result = FileHandler.is_allowed_file(filename)
            passed = result == should_pass
            self.log_test(
                f"التحقق من الملف '{filename}'",
                passed,
                f"- النتيجة: {result}"
            )

    def test_safe_path_validation(self):
        """اختبار التحقق من أمان المسارات"""
        print("\n" + "="*80)
        print("🔐 اختبار التحقق من أمان المسارات (Path Traversal)")
        print("="*80)

        base_dir = self.temp_dir

        test_cases = [
            (os.path.join(base_dir, "file.pdf"), True),
            (os.path.join(base_dir, "subdir", "file.pdf"), True),
            ("/etc/passwd", False),
            ("../../../etc/passwd", False),
        ]

        for filepath, should_pass in test_cases:
            result = FileHandler.validate_file_path(filepath, base_dir)
            passed = result == should_pass
            self.log_test(
                f"التحقق من المسار '{os.path.basename(filepath)}'",
                passed,
                f"- آمن: {result}"
            )

    def test_file_size_handling(self):
        """اختبار معالجة أحجام الملفات"""
        print("\n" + "="*80)
        print("📦 اختبار معالجة أحجام الملفات")
        print("="*80)

        # إنشاء ملفات اختبار بأحجام مختلفة
        test_sizes = [
            (1024, "1 KB"),
            (1024 * 1024, "1 MB"),
            (10 * 1024 * 1024, "10 MB"),
            (50 * 1024 * 1024, "50 MB"),
        ]

        for size, expected_label in test_sizes:
            # إنشاء ملف مؤقت
            test_file = os.path.join(self.temp_dir, f"test_{size}.bin")
            with open(test_file, 'wb') as f:
                f.write(b'0' * size)

            # الحصول على حجم الملف بصيغة قابلة للقراءة
            size_str = FileHandler.get_file_size(test_file)

            # التحقق من أن الحجم يحتوي على الوحدة الصحيحة
            passed = any(unit in size_str for unit in ['B', 'KB', 'MB', 'GB'])
            self.log_test(
                f"حساب حجم الملف ({expected_label})",
                passed,
                f"- النتيجة: {size_str}"
            )

            # حذف الملف المؤقت
            os.remove(test_file)

    def test_mime_type_detection(self):
        """اختبار كشف نوع MIME"""
        print("\n" + "="*80)
        print("🎯 اختبار كشف نوع MIME")
        print("="*80)

        test_files = [
            ("document.pdf", "application/pdf"),
            ("presentation.pptx", "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
            ("image.jpg", "image/jpeg"),
            ("image.png", "image/png"),
        ]

        for filename, expected_mime in test_files:
            mime_type = FileHandler.get_mime_type(filename)
            passed = mime_type == expected_mime
            self.log_test(
                f"كشف نوع MIME للملف '{filename}'",
                passed,
                f"- النوع: {mime_type}"
            )

    def test_download_manager(self):
        """اختبار مدير التنزيلات"""
        print("\n" + "="*80)
        print("⬇️  اختبار مدير التنزيلات")
        print("="*80)

        dm = DownloadManager(self.temp_dir)

        # إنشاء ملف اختبار
        test_file = os.path.join(self.temp_dir, "test_document.pdf")
        with open(test_file, 'w') as f:
            f.write("Test PDF content")

        # اختبار تحضير التنزيل
        file_info, error = dm.prepare_download("test_document.pdf")
        passed = file_info is not None and error is None
        self.log_test(
            "تحضير الملف للتنزيل",
            passed,
            f"- الخطأ: {error}" if error else ""
        )

        # اختبار ملف غير موجود
        file_info, error = dm.prepare_download("nonexistent.pdf")
        passed = file_info is None and error is not None
        self.log_test(
            "معالجة الملف غير الموجود",
            passed,
            f"- الخطأ: {error}"
        )

    def test_background_processing(self):
        """اختبار المعالجة في الخلفية"""
        print("\n" + "="*80)
        print("⚙️  اختبار المعالجة في الخلفية")
        print("="*80)

        # متغير لتتبع تنفيذ الدالة
        execution_log = []

        def test_function(value):
            """دالة اختبار"""
            time.sleep(0.5)
            execution_log.append(value)

        # تشغيل معالجة غير متزامنة
        result = BackgroundProcessor.process_async(test_function, "test_value")
        passed = result is True
        self.log_test(
            "بدء معالجة غير متزامنة",
            passed
        )

        # انتظار انتهاء المعالجة
        BackgroundProcessor.wait_for_completion(timeout=5)
        passed = len(execution_log) > 0 and execution_log[0] == "test_value"
        self.log_test(
            "انتهاء المعالجة غير المتزامنة",
            passed,
            f"- السجل: {execution_log}"
        )

    def test_cleanup_functionality(self):
        """اختبار وظيفة التنظيف"""
        print("\n" + "="*80)
        print("🧹 اختبار وظيفة التنظيف")
        print("="*80)

        # إنشاء ملفات اختبار
        test_files = [
            os.path.join(self.temp_dir, "file1.pdf"),
            os.path.join(self.temp_dir, "file2.pptx"),
            os.path.join(self.temp_dir, "file3.txt"),
        ]

        for filepath in test_files:
            with open(filepath, 'w') as f:
                f.write("test content")

        # التحقق من وجود الملفات
        files_exist = all(os.path.exists(f) for f in test_files)
        self.log_test(
            "إنشاء ملفات الاختبار",
            files_exist
        )

        # اختبار التأكد من وجود المجلد
        result = FileHandler.ensure_directory(self.temp_dir)
        self.log_test(
            "التأكد من وجود المجلد",
            result is True
        )

    def test_error_handling(self):
        """اختبار معالجة الأخطاء"""
        print("\n" + "="*80)
        print("⚠️  اختبار معالجة الأخطاء")
        print("="*80)

        # اختبار ملف غير موجود
        dm = DownloadManager(self.temp_dir)
        file_info, error = dm.prepare_download("nonexistent_file.pdf")
        passed = error is not None
        self.log_test(
            "معالجة خطأ الملف غير الموجود",
            passed,
            f"- الخطأ: {error}"
        )

        # اختبار مسار غير صحيح
        result = FileHandler.validate_file_path("/invalid/path", self.temp_dir)
        passed = result is False
        self.log_test(
            "معالجة خطأ المسار غير الصحيح",
            passed
        )

    def run_all_tests(self):
        """تشغيل جميع الاختبارات"""
        print("\n" + "="*80)
        print("🧪 بدء الاختبارات الشاملة لعمليات التنزيل والمعالجة")
        print("="*80)

        self.test_file_validation()
        self.test_safe_path_validation()
        self.test_file_size_handling()
        self.test_mime_type_detection()
        self.test_download_manager()
        self.test_background_processing()
        self.test_cleanup_functionality()
        self.test_error_handling()

        # طباعة النتائج النهائية
        self.print_results()

        # تنظيف المجلد المؤقت
        import shutil
        shutil.rmtree(self.temp_dir)

        return self.results['failed'] == 0

    def print_results(self):
        """طباعة النتائج النهائية"""
        print("\n" + "="*80)
        print("📊 النتائج النهائية")
        print("="*80)

        for test in self.results['tests']:
            print(test)

        print("\n" + "="*80)
        total = self.results['passed'] + self.results['failed']
        print(f"إجمالي الاختبارات: {total}")
        print(f"✓ نجح: {self.results['passed']}")
        print(f"✗ فشل: {self.results['failed']}")
        print(f"نسبة النجاح: {(self.results['passed']/total*100):.1f}%" if total > 0 else "N/A")
        print("="*80 + "\n")


if __name__ == "__main__":
    tester = DownloadProcessingTests()
    success = tester.run_all_tests()
    sys.exit(0 if success else 1)
