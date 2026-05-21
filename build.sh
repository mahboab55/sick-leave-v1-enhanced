#!/bin/bash

set -e  # إيقاف التنفيذ عند أي خطأ

echo "🔧 بدء إعداد البيئة على Render..."

# تحديث pip
echo "📦 تحديث pip..."
pip install --upgrade pip setuptools wheel

# تثبيت المتطلبات
echo "📥 تثبيت المتطلبات..."
pip install -r requirements.txt

# إنشاء المجلدات المطلوبة
echo "📁 إنشاء المجلدات..."
mkdir -p instance
mkdir -p static/uploads
mkdir -p static/downloads
mkdir -p static/logos

# التأكد من وجود قالب PowerPoint
echo "📄 التحقق من قالب PowerPoint..."
if [ ! -f "static/js/inputt.pptx" ]; then
    echo "⚠️  تحذير: قالب PowerPoint غير موجود في static/js/"
else
    echo "✓ قالب PowerPoint موجود"
fi

# تهيئة قاعدة البيانات
echo "🗄️  تهيئة قاعدة البيانات..."
python3 << 'EOF'
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from app import app, init_db
    with app.app_context():
        init_db()
    print("✓ تم تهيئة قاعدة البيانات بنجاح")
    print("✓ تم إنشاء حساب المدير الافتراضي")
    print("  اسم المستخدم: admin")
    print("  كلمة المرور: admin123")
except Exception as e:
    print(f"✗ خطأ في تهيئة قاعدة البيانات: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
EOF

echo ""
echo "✅ تم إعداد البيئة بنجاح!"
echo ""
echo "🚀 التطبيق جاهز للتشغيل على Render"
