"""
اختبار شامل لجميع وظائف التطبيق
Comprehensive Testing Suite
"""

import os
import sys
import sqlite3
import requests
import json
from datetime import datetime

# إضافة المسار الأساسي
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

BASE_URL = "http://127.0.0.1:5000"
DB_PATH = os.path.join(os.path.dirname(__file__), "instance", "app.sqlite3")

class TestResults:
    def __init__(self):
        self.tests = []
        self.passed = 0
        self.failed = 0

    def add_test(self, name, passed, message=""):
        status = "✓ PASS" if passed else "✗ FAIL"
        self.tests.append(f"{status}: {name} {message}")
        if passed:
            self.passed += 1
        else:
            self.failed += 1

    def print_results(self):
        print("\n" + "="*80)
        print("نتائج الاختبار الشاملة")
        print("="*80 + "\n")
        for test in self.tests:
            print(test)
        print("\n" + "="*80)
        print(f"إجمالي: {self.passed + self.failed} | نجح: {self.passed} | فشل: {self.failed}")
        print("="*80 + "\n")


def test_database_structure():
    """اختبار هيكل قاعدة البيانات"""
    print("\n📊 اختبار هيكل قاعدة البيانات...")
    results = TestResults()

    if not os.path.exists(DB_PATH):
        results.add_test("وجود قاعدة البيانات", False, "- قاعدة البيانات غير موجودة")
        return results

    results.add_test("وجود قاعدة البيانات", True)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # التحقق من الجداول
    tables_to_check = ['users', 'sick_leaves']
    for table in tables_to_check:
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,))
        exists = cursor.fetchone() is not None
        results.add_test(f"جدول '{table}'", exists)

    # التحقق من الأعمدة في جدول sick_leaves
    cursor.execute("PRAGMA table_info(sick_leaves)")
    columns = {col[1] for col in cursor.fetchall()}
    
    required_columns = [
        'id', 'user_id', 'random_code', 'patient_name', 'id_number',
        'hospital_name', 'physician_name', 'image_path', 'created_at'
    ]
    
    for col in required_columns:
        results.add_test(f"عمود '{col}' في sick_leaves", col in columns)

    conn.close()
    results.print_results()
    return results


def test_api_routes():
    """اختبار المسارات الأساسية"""
    print("\n🌐 اختبار المسارات الأساسية...")
    results = TestResults()

    routes = [
        ("/", "GET", 200),
        ("/login", "GET", 200),
        ("/form", "GET", 302),  # يجب إعادة التوجيه إلى login
        ("/my-records", "GET", 302),
        ("/admin/records", "GET", 302),
    ]

    for route, method, expected_status in routes:
        try:
            if method == "GET":
                response = requests.get(f"{BASE_URL}{route}", timeout=5, allow_redirects=False)
            status_ok = response.status_code == expected_status
            results.add_test(f"المسار {route}", status_ok, f"- الحالة: {response.status_code}")
        except Exception as e:
            results.add_test(f"المسار {route}", False, f"- خطأ: {str(e)}")

    results.print_results()
    return results


def test_translation_system():
    """اختبار نظام الترجمة"""
    print("\n🔤 اختبار نظام الترجمة...")
    results = TestResults()

    # استيراد الدالة من app.py
    try:
        from app import fallback_translate, GLOSSARY
        
        test_terms = [
            ("طبيب أسنان", "Dentist"),
            ("جراح", "Surgeon"),
            ("أخصائي قلب", "Cardiologist"),
            ("تاريخ الدخول", "Admission Date"),
            ("مستشفى", "Hospital"),
        ]

        for arabic, expected_english in test_terms:
            translation = fallback_translate(arabic)
            is_correct = translation == expected_english
            results.add_test(f"ترجمة '{arabic}'", is_correct, f"- النتيجة: {translation}")

    except Exception as e:
        results.add_test("تحميل نظام الترجمة", False, f"- خطأ: {str(e)}")

    results.print_results()
    return results


def test_responsive_design():
    """اختبار التصميم المتجاوب"""
    print("\n📱 اختبار التصميم المتجاوب...")
    results = TestResults()

    try:
        response = requests.get(f"{BASE_URL}/", timeout=5)
        html = response.text

        # التحقق من وجود meta viewport
        has_viewport = 'viewport' in html
        results.add_test("Meta viewport", has_viewport)

        # التحقق من وجود CSS محسّن (بالبحث في الملفات الثابتة)
        css_path = "/home/ubuntu/sick-leave-v1-stable/static/css/styles.css"
        with open(css_path, 'r') as f:
            css_content = f.read()
            has_responsive_css = '@media' in css_content and 'max-width' in css_content
            results.add_test("CSS متجاوب (@media)", has_responsive_css)
            
            has_flex_grid = 'display: flex' in css_content or 'display: grid' in css_content
            results.add_test("نظام شبكة (Flex/Grid)", has_flex_grid)

    except Exception as e:
        results.add_test("اختبار التصميم المتجاوب", False, f"- خطأ: {str(e)}")

    results.print_results()
    return results


def test_file_upload_validation():
    """اختبار التحقق من رفع الملفات"""
    print("\n📁 اختبار التحقق من رفع الملفات...")
    results = TestResults()

    try:
        from utils.data_validator import DataValidator
        
        # اختبار التحقق من امتدادات الملفات
        valid_ext = 'jpg'
        invalid_ext = 'exe'
        
        results.add_test("امتداد صورة صحيح", valid_ext in DataValidator.ALLOWED_IMAGE_EXTENSIONS)
        results.add_test("امتداد ملف غير صحيح", invalid_ext not in DataValidator.ALLOWED_IMAGE_EXTENSIONS)

        # اختبار التحقق من رقم الهوية
        valid_id = "1234567890"
        invalid_id = "123"
        
        _, error1 = DataValidator.validate_id_number(valid_id)
        _, error2 = DataValidator.validate_id_number(invalid_id)
        
        results.add_test("رقم هوية صحيح", error1 is None)
        results.add_test("رقم هوية غير صحيح", error2 is not None)

    except Exception as e:
        results.add_test("اختبار التحقق من الملفات", False, f"- خطأ: {str(e)}")

    results.print_results()
    return results


def test_data_persistence():
    """اختبار حفظ البيانات"""
    print("\n💾 اختبار حفظ البيانات...")
    results = TestResults()

    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        # التحقق من وجود بيانات في جدول sick_leaves
        cursor.execute("SELECT COUNT(*) as total_count FROM sick_leaves")
        row = cursor.fetchone()
        count = row[0] if row else 0
        
        results.add_test("جدول sick_leaves متاح للاستخدام", True)

        # التحقق من أن البيانات المحفوظة لها تاريخ إنشاء (إذا وجدت)
        cursor.execute("SELECT created_at FROM sick_leaves LIMIT 1")
        row = cursor.fetchone()
        if row:
            has_created_at = row['created_at'] is not None
            results.add_test("وجود تاريخ الإنشاء", has_created_at)
        else:
            results.add_test("وجود تاريخ الإنشاء (لا توجد بيانات حالياً)", True)

        conn.close()
    except Exception as e:
        results.add_test("اختبار حفظ البيانات", False, f"- خطأ: {str(e)}")

    results.print_results()
    return results


def test_navigation_links():
    """اختبار روابط التنقل في القوالب"""
    print("\n🔗 اختبار روابط التنقل في القوالب...")
    results = TestResults()

    try:
        template_path = "/home/ubuntu/sick-leave-v1-stable/templates/index.html"
        with open(template_path, 'r') as f:
            html = f.read()

        navigation_links = [
            ('الرئيسية', 'index'),
            ('إنشاء تقرير', 'form'),
            ('سجلاتي', 'my_records'),
            ('الإدارة', 'admin_dashboard'),
            ('كل السجلات', 'admin_records'),
        ]

        for link_text, url_name in navigation_links:
            has_link = url_name in html
            results.add_test(f"رابط '{link_text}' في القالب", has_link)

    except Exception as e:
        results.add_test("اختبار روابط التنقل", False, f"- خطأ: {str(e)}")

    results.print_results()
    return results


def run_all_tests():
    """تشغيل جميع الاختبارات"""
    print("\n" + "="*80)
    print("🧪 بدء الاختبارات الشاملة للتطبيق")
    print("="*80)

    all_results = []
    
    all_results.append(test_database_structure())
    all_results.append(test_api_routes())
    all_results.append(test_translation_system())
    all_results.append(test_responsive_design())
    all_results.append(test_file_upload_validation())
    all_results.append(test_data_persistence())
    all_results.append(test_navigation_links())

    # ملخص النتائج
    total_passed = sum(r.passed for r in all_results)
    total_failed = sum(r.failed for r in all_results)
    total_tests = total_passed + total_failed

    print("\n" + "="*80)
    print("📈 ملخص النتائج النهائي")
    print("="*80)
    print(f"إجمالي الاختبارات: {total_tests}")
    print(f"✓ نجح: {total_passed}")
    print(f"✗ فشل: {total_failed}")
    print(f"نسبة النجاح: {(total_passed/total_tests*100):.1f}%" if total_tests > 0 else "N/A")
    print("="*80 + "\n")

    return total_failed == 0


if __name__ == "__main__":
    import time
    time.sleep(2)  # انتظر تشغيل التطبيق
    
    success = run_all_tests()
    sys.exit(0 if success else 1)
