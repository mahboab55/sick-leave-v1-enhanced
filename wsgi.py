#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
WSGI entry point للتطبيق
يُستخدم مع Gunicorn على Render
"""

import os
import sys
import logging

# إضافة مسار التطبيق
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# إعداد السجلات
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

try:
    from app import app, init_db
    
    # تهيئة قاعدة البيانات عند البدء
    with app.app_context():
        init_db()
        logger.info("✓ تم تهيئة قاعدة البيانات بنجاح")
    
    logger.info("✓ تم تحميل التطبيق بنجاح")
    
except Exception as e:
    logger.error(f"✗ خطأ في تحميل التطبيق: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

if __name__ == "__main__":
    app.run()
