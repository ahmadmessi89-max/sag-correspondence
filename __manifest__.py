# -*- coding: utf-8 -*-
{
    'name': 'الصادرة والواردة (البريد الرسمي)',
    'version': '19.0.1.0.0',
    'category': 'Administration',
    'summary': 'إدارة الكتب الصادرة والواردة والتحويل الإلكتروني للأقسام والتقارير التفاعلية',
    'description': """
        موديول متكامل لإدارة الكتب الصادرة والواردة والمذكرات الداخلية:
        - تسلسل تلقائي للتوريد والصدور (و / ص / د).
        - دعم تعدد الجهات المُصدِرة والمُستقبِلة.
        - التحويل الإلكتروني للأقسام مع تنبيهات ومتابعة الاطلاع والاستلام.
        - عزل الصلاحيات بين شعبة الصادرة والواردة وبقية الأقسام.
        - لوحة إحصائيات تفاعلية (Graph & Pivot) وتقرير فترة تفصيلي مع طباعة PDF.
    """,
    'author': 'SAG Group',
    'depends': ['base', 'mail', 'hr'],
    'data': [
        'security/corr_security.xml',
        'security/ir.model.access.csv',
        'data/corr_sequence.xml',
        'report/corr_report.xml',
        'views/corr_views.xml',
    ],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}
