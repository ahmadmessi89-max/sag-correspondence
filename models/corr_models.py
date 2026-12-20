# -*- coding: utf-8 -*-
from datetime import datetime
from odoo import api, fields, models
from odoo.exceptions import UserError


class CorrEntity(models.Model):
    _name = 'x_corr_entity'
    _description = 'الجهات الصادرة والمستقبلة'
    _rec_name = 'x_name'

    x_name = fields.Char(string='اسم الجهة', required=True)
    x_entity_type = fields.Selection([
        ('gov', 'جهة حكومية / رسمية'),
        ('company', 'شركة / قطاع خاص'),
        ('internal', 'إدارة / فرع داخلي'),
        ('other', 'جهة أخرى'),
    ], string='نوع الجهة', default='gov')
    x_phone = fields.Char(string='رقم الهاتف')
    x_address = fields.Char(string='العنوان / المقر')
    x_notes = fields.Text(string='ملاحظات')
    x_active = fields.Boolean(string='نشط', default=True)


class CorrCategory(models.Model):
    _name = 'x_corr_category'
    _description = 'تصنيفات الكتب'
    _rec_name = 'x_name'

    x_name = fields.Char(string='اسم التصنيف', required=True)
    x_color = fields.Integer(string='اللون')


class CorrBook(models.Model):
    _name = 'x_corr_book'
    _description = 'الكتب الصادرة والواردة'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'x_name'
    _order = 'x_book_date desc, id desc'

    x_name = fields.Char(string='المرجع', compute='_compute_x_name', store=True)
    x_doc_type = fields.Selection([
        ('incoming', 'وارد'),
        ('outgoing', 'صادر'),
        ('internal', 'مذكرة / تعميم داخلي'),
    ], string='نوع الكتاب', required=True, default='incoming', tracking=True)
    x_priority = fields.Selection([
        ('normal', 'عادي'),
        ('urgent', 'عاجل'),
        ('very_urgent', 'عاجل جداً'),
        ('confidential', 'سري'),
    ], string='درجة الأهمية', default='normal', tracking=True)
    x_category_id = fields.Many2one('x_corr_category', string='التصنيف')
    x_book_number = fields.Char(string='رقم الكتاب', required=True, tracking=True)
    x_book_date = fields.Date(string='تاريخ الكتاب', required=True, default=fields.Date.context_today, tracking=True)
    x_registry_number = fields.Char(string='رقم التوريد / الصادر', tracking=True)
    x_registry_date = fields.Date(string='تاريخ التوريد / الإدخال')

    x_sender_entity_ids = fields.Many2many(
        'x_corr_entity', 'x_corr_book_sender_rel', 'book_id', 'entity_id',
        string='الجهات المُصدِرة للكتاب'
    )
    x_receiver_entity_ids = fields.Many2many(
        'x_corr_entity', 'x_corr_book_receiver_rel', 'book_id', 'entity_id',
        string='الجهات المُستقبِلة للكتاب'
    )
    x_subject = fields.Char(string='موضوع الكتاب', required=True, tracking=True)
    x_summary = fields.Text(string='ملخص المضمون والملاحظات')

    x_company_id = fields.Many2one('res.company', string='الفرع / الشركة المعنية', default=lambda self: self.env.company)
    x_department_id = fields.Many2one('hr.department', string='القسم المحول إليه الكتاب', tracking=True)
    x_cc_department_ids = fields.Many2many(
        'hr.department', 'x_corr_book_cc_dept_rel', 'book_id', 'department_id',
        string='أقسام إضافية للاطلاع (نسخة إلى)'
    )
    x_assigned_employee_id = fields.Many2one('hr.employee', string='الموظف المحول إليه')
    x_assigned_user_id = fields.Many2one('res.users', string='المستخدم المسؤول')
    x_courier_name = fields.Char(string='اسم المستلم / المخول')
    x_forward_date = fields.Datetime(string='تاريخ التحويل للقسم', readonly=True)

    x_document = fields.Binary(string='نسخة الكتاب المصورة (PDF / صورة)', attachment=True)
    x_document_filename = fields.Char(string='اسم ملف الكتاب')
    x_attachment_ids = fields.Many2many(
        'ir.attachment', 'x_corr_book_attach_rel', 'book_id', 'attachment_id',
        string='المرفقات والأوليات الإضافية'
    )

    x_state = fields.Selection([
        ('draft', 'مسودة'),
        ('registered', 'تم التوريد / الصدور'),
        ('forwarded', 'محول للقسم (بانتظار الاطلاع)'),
        ('viewed', 'تم الاطلاع / قيد المتابعة'),
        ('done', 'منجز / مؤرشف'),
    ], string='الحالة', default='draft', tracking=True)
    x_viewed_by_id = fields.Many2one('res.users', string='تم الاطلاع بواسطة', readonly=True)
    x_viewed_date = fields.Datetime(string='تاريخ ووقت الاطلاع', readonly=True)
    x_reply_notes = fields.Text(string='إجراءات وردود القسم')
    x_is_overdue = fields.Boolean(string='متأخر عن الاطلاع', compute='_compute_is_overdue')

    @api.depends('x_doc_type', 'x_registry_number', 'x_book_number', 'x_subject')
    def _compute_x_name(self):
        type_lbl = {'incoming': 'وارد', 'outgoing': 'صادر', 'internal': 'داخلي'}
        for rec in self:
            lbl = type_lbl.get(rec.x_doc_type or 'incoming', 'كتاب')
            ref = rec.x_registry_number or rec.x_book_number or str(rec.id or 'جديد')
            rec.x_name = f"{lbl} [{ref}] - {rec.x_subject or ''}"

    @api.depends('x_state', 'x_forward_date')
    def _compute_is_overdue(self):
        now = fields.Datetime.now()
        for rec in self:
            if rec.x_state == 'forwarded' and rec.x_forward_date:
                rec.x_is_overdue = (now - rec.x_forward_date).total_seconds() > (48 * 3600)
            else:
                rec.x_is_overdue = False

    def _ensure_registry_number(self):
        seq_map = {
            'incoming': 'x_corr_incoming',
            'outgoing': 'x_corr_outgoing',
            'internal': 'x_corr_internal',
        }
        for rec in self:
            vals = {}
            if not rec.x_registry_date:
                vals['x_registry_date'] = fields.Date.today()
            if not rec.x_registry_number:
                seq_code = seq_map.get(rec.x_doc_type or 'incoming', 'x_corr_incoming')
                vals['x_registry_number'] = self.env['ir.sequence'].next_by_code(seq_code) or str(rec.id)
            if vals:
                rec.write(vals)

    def action_register(self):
        for rec in self:
            rec._ensure_registry_number()
            rec.write({'x_state': 'registered'})
            rec.message_post(body=f"تم إكمال التوريد/الصدور برقم سجل ({rec.x_registry_number}) بتاريخ {rec.x_registry_date}.")

    def action_forward(self):
        for rec in self:
            if not rec.x_department_id and not rec.x_assigned_user_id:
                raise UserError('يرجى تحديد القسم المحول إليه أو المستخدم المسؤول قبل التحويل!')
            rec._ensure_registry_number()
            vals = {
                'x_state': 'forwarded',
                'x_forward_date': fields.Datetime.now(),
            }
            target_user = rec.x_assigned_user_id
            if not target_user and rec.x_assigned_employee_id and rec.x_assigned_employee_id.user_id:
                target_user = rec.x_assigned_employee_id.user_id
                vals['x_assigned_user_id'] = target_user.id
            if not target_user and rec.x_department_id and rec.x_department_id.manager_id and rec.x_department_id.manager_id.user_id:
                target_user = rec.x_department_id.manager_id.user_id
                vals['x_assigned_user_id'] = target_user.id
            rec.write(vals)
            dept_name = rec.x_department_id.name if rec.x_department_id else '-'
            rec.message_post(body=f"تم تحويل الكتاب إلكترونياً إلى قسم ({dept_name}) للاطلاع والمتابعة.")
            if target_user:
                rec.activity_schedule(
                    'mail.mail_activity_data_todo',
                    user_id=target_user.id,
                    summary=f"كتاب محول للاطلاع: {rec.x_subject or rec.x_name}",
                    note=f"يرجى الاطلاع على الكتاب رقم ({rec.x_book_number or rec.x_registry_number}) وتأكيد الاستلام.",
                )

    def action_view_confirm(self):
        for rec in self:
            rec.write({
                'x_state': 'viewed',
                'x_viewed_by_id': self.env.user.id,
                'x_viewed_date': fields.Datetime.now(),
            })
            acts = rec.activity_ids.filtered(lambda a: a.user_id.id == self.env.user.id)
            if acts:
                acts.action_feedback(feedback='تم الاطلاع والاستلام')
            rec.message_post(body=f"تم تأكيد الاطلاع والاستلام إلكترونياً بواسطة: {self.env.user.name}")

    def action_done(self):
        for rec in self:
            rec.write({'x_state': 'done'})
            if rec.activity_ids:
                rec.activity_ids.action_feedback(feedback='منجز ومؤرشف')
            rec.message_post(body=f"تم إنجاز وأرشفة الكتاب بواسطة: {self.env.user.name}")

    def action_reset_draft(self):
        self.write({'x_state': 'draft'})


class CorrReportWizard(models.TransientModel):
    _name = 'x_corr_report_wizard'
    _description = 'معالج تقرير الصادرة والواردة'

    x_name = fields.Char(string='عنوان التقرير')
    x_date_from = fields.Date(string='من تاريخ', required=True, default=lambda self: fields.Date.today().replace(day=1))
    x_date_to = fields.Date(string='إلى تاريخ', required=True, default=fields.Date.context_today)
    x_doc_type = fields.Selection([
        ('all', 'كافة الكتب (صادر ووارد وداخلي)'),
        ('incoming', 'الكتب الواردة فقط'),
        ('outgoing', 'الكتب الصادرة فقط'),
        ('internal', 'المذكرات الداخلية فقط'),
    ], string='نوع الكتاب', default='all')
    x_entity_id = fields.Many2one('x_corr_entity', string='الجهة (اختياري)')
    x_department_id = fields.Many2one('hr.department', string='القسم (اختياري)')
    x_company_id = fields.Many2one('res.company', string='الفرع / الشركة (اختياري)')
    x_include_details = fields.Boolean(string='تضمين الكشف التفصيلي للكتب', default=True)
    x_report_html = fields.Html(string='معاينة التقرير التفاعلي', sanitize=False)

    def action_generate_report(self):
        type_lbl = {'incoming': 'وارد', 'outgoing': 'صادر', 'internal': 'داخلي'}
        state_lbl = {
            'draft': 'مسودة',
            'registered': 'تم التوريد',
            'forwarded': 'محول للقسم',
            'viewed': 'تم الاطلاع',
            'done': 'منجز',
        }
        for wiz in self:
            d_from = str(wiz.x_date_from)
            d_to = str(wiz.x_date_to)
            domain = [('x_book_date', '>=', d_from), ('x_book_date', '<=', d_to)]
            if wiz.x_doc_type and wiz.x_doc_type != 'all':
                domain.append(('x_doc_type', '=', wiz.x_doc_type))
            if wiz.x_company_id:
                domain.append(('x_company_id', '=', wiz.x_company_id.id))
            if wiz.x_department_id:
                domain.append(('x_department_id', '=', wiz.x_department_id.id))
            if wiz.x_entity_id:
                domain.extend(['|', ('x_sender_entity_ids', 'in', [wiz.x_entity_id.id]), ('x_receiver_entity_ids', 'in', [wiz.x_entity_id.id])])

            books = self.env['x_corr_book'].search(domain, order='x_book_date desc, id desc')
            total_cnt = len(books)
            inc_cnt = len(books.filtered(lambda b: b.x_doc_type == 'incoming'))
            out_cnt = len(books.filtered(lambda b: b.x_doc_type == 'outgoing'))
            int_cnt = len(books.filtered(lambda b: b.x_doc_type == 'internal'))
            viewed_cnt = len(books.filtered(lambda b: b.x_state in ['viewed', 'done']))
            pending_cnt = len(books.filtered(lambda b: b.x_state == 'forwarded'))
            overdue_cnt = len(books.filtered(lambda b: b.x_is_overdue))

            ent_stats = {}
            for b in books:
                s_names = [e.x_name for e in b.x_sender_entity_ids if e.x_name]
                r_names = [e.x_name for e in b.x_receiver_entity_ids if e.x_name]
                if b.x_doc_type == 'incoming':
                    for nm in s_names:
                        ent_stats.setdefault(nm, {'in': 0, 'out': 0})
                        ent_stats[nm]['in'] += 1
                elif b.x_doc_type == 'outgoing':
                    for nm in r_names:
                        ent_stats.setdefault(nm, {'in': 0, 'out': 0})
                        ent_stats[nm]['out'] += 1
                else:
                    for nm in s_names + r_names:
                        ent_stats.setdefault(nm, {'in': 0, 'out': 0})
                        ent_stats[nm]['out'] += 1

            dept_stats = {}
            for b in books:
                dname = b.x_department_id.name if b.x_department_id else 'غير محول لقسم'
                dept_stats.setdefault(dname, {'total': 0, 'forwarded': 0, 'viewed': 0, 'done': 0})
                dept_stats[dname]['total'] += 1
                if b.x_state == 'forwarded':
                    dept_stats[dname]['forwarded'] += 1
                elif b.x_state == 'viewed':
                    dept_stats[dname]['viewed'] += 1
                elif b.x_state == 'done':
                    dept_stats[dname]['done'] += 1

            html_parts = [
                '<div dir="rtl" style="font-family: Almarai, Tahoma, sans-serif; padding: 10px;">',
                f'<h3 style="color: #1b365d; border-bottom: 2px solid #1b365d; padding-bottom: 6px;">📊 ملخص الصادرة والواردة للفترة ({d_from} إلى {d_to})</h3>',
                '<div style="display: flex; gap: 10px; flex-wrap: wrap; margin: 12px 0;">',
                f'<div style="background:#f0f7ff; border:1px solid #bfdbfe; border-radius:6px; padding:10px 16px; min-width:120px; text-align:center;"><div style="font-size:12px;color:#1e40af;">إجمالي الكتب</div><div style="font-size:22px;font-weight:bold;color:#1b365d;">{total_cnt}</div></div>',
                f'<div style="background:#ecfdf5; border:1px solid #a7f3d0; border-radius:6px; padding:10px 16px; min-width:120px; text-align:center;"><div style="font-size:12px;color:#065f46;">الكتب الواردة</div><div style="font-size:22px;font-weight:bold;color:#047857;">{inc_cnt}</div></div>',
                f'<div style="background:#eff6ff; border:1px solid #93c5fd; border-radius:6px; padding:10px 16px; min-width:120px; text-align:center;"><div style="font-size:12px;color:#1d4ed8;">الكتب الصادرة</div><div style="font-size:22px;font-weight:bold;color:#1d4ed8;">{out_cnt}</div></div>',
                f'<div style="background:#f5f3ff; border:1px solid #ddd6fe; border-radius:6px; padding:10px 16px; min-width:120px; text-align:center;"><div style="font-size:12px;color:#5b21b6;">داخلي / تعميم</div><div style="font-size:22px;font-weight:bold;color:#6d28d9;">{int_cnt}</div></div>',
                f'<div style="background:#f0fdf4; border:1px solid #bbf7d0; border-radius:6px; padding:10px 16px; min-width:120px; text-align:center;"><div style="font-size:12px;color:#166534;">تم الاطلاع / منجز</div><div style="font-size:22px;font-weight:bold;color:#15803d;">{viewed_cnt}</div></div>',
                f'<div style="background:#fffbeb; border:1px solid #fde68a; border-radius:6px; padding:10px 16px; min-width:120px; text-align:center;"><div style="font-size:12px;color:#92400e;">بانتظار الاطلاع</div><div style="font-size:22px;font-weight:bold;color:#b45309;">{pending_cnt}</div></div>',
                f'<div style="background:#fef2f2; border:1px solid #fecaca; border-radius:6px; padding:10px 16px; min-width:120px; text-align:center;"><div style="font-size:12px;color:#991b1b;">متأخرة (+48 ساعة)</div><div style="font-size:22px;font-weight:bold;color:#dc2626;">{overdue_cnt}</div></div>',
                '</div>',
                '<h4 style="color:#1b365d; margin-top:16px;">🏢 إحصائية الجهات المُرسِلة والمُستقبِلة</h4>',
                '<table class="table table-sm table-bordered" style="width:100%; border-collapse:collapse; font-size:13px;"><thead><tr style="background:#1b365d; color:#fff;"><th>الجهة</th><th style="text-align:center;">وارد منها</th><th style="text-align:center;">صادر إليها</th><th style="text-align:center;">الإجمالي</th></tr></thead><tbody>',
            ]
            for ename, counts in sorted(ent_stats.items(), key=lambda x: x[1]['in'] + x[1]['out'], reverse=True):
                tot_e = counts['in'] + counts['out']
                html_parts.append(f'<tr><td>{ename}</td><td style="text-align:center;">{counts["in"]}</td><td style="text-align:center;">{counts["out"]}</td><td style="text-align:center;font-weight:bold;">{tot_e}</td></tr>')
            if not ent_stats:
                html_parts.append('<tr><td colspan="4" style="text-align:center;">لا توجد جهات مسجلة في هذه الفترة</td></tr>')
            html_parts.append('</tbody></table>')

            html_parts.append('<h4 style="color:#1b365d; margin-top:16px;">🏛️ أداء ومتابعة الأقسام</h4>')
            html_parts.append('<table class="table table-sm table-bordered" style="width:100%; border-collapse:collapse; font-size:13px;"><thead><tr style="background:#334155; color:#fff;"><th>القسم</th><th style="text-align:center;">الإجمالي</th><th style="text-align:center;">بانتظار الاطلاع</th><th style="text-align:center;">تم الاطلاع</th><th style="text-align:center;">منجز</th></tr></thead><tbody>')
            for dname, dc in sorted(dept_stats.items(), key=lambda x: x[1]['total'], reverse=True):
                html_parts.append(f'<tr><td>{dname}</td><td style="text-align:center;font-weight:bold;">{dc["total"]}</td><td style="text-align:center;color:#b45309;">{dc["forwarded"]}</td><td style="text-align:center;color:#047857;">{dc["viewed"]}</td><td style="text-align:center;color:#1d4ed8;">{dc["done"]}</td></tr>')
            html_parts.append('</tbody></table>')

            if wiz.x_include_details:
                html_parts.append('<h4 style="color:#1b365d; margin-top:16px;">📄 الكشف التفصيلي للكتب</h4>')
                html_parts.append('<table class="table table-sm table-bordered" style="width:100%; border-collapse:collapse; font-size:12px;"><thead><tr style="background:#1b365d; color:#fff;"><th>ت</th><th>النوع</th><th>رقم السجل</th><th>رقم الكتاب وتاريخه</th><th>الجهات المُصدِرة</th><th>الجهات المُستقبِلة</th><th>الموضوع</th><th>القسم</th><th>المستلم / المخول</th><th>الحالة</th></tr></thead><tbody>')
                for idx, b in enumerate(books, 1):
                    s_nm = '، '.join([e.x_name for e in b.x_sender_entity_ids if e.x_name]) or '-'
                    r_nm = '، '.join([e.x_name for e in b.x_receiver_entity_ids if e.x_name]) or '-'
                    d_nm = b.x_department_id.name if b.x_department_id else '-'
                    html_parts.append(
                        f'<tr><td>{idx}</td><td>{type_lbl.get(b.x_doc_type, "-")}</td>'
                        f'<td>{b.x_registry_number or "-"}</td><td>{b.x_book_number or "-"} ({b.x_book_date or "-"})</td>'
                        f'<td>{s_nm}</td><td>{r_nm}</td><td>{b.x_subject or "-"}</td>'
                        f'<td>{d_nm}</td><td>{b.x_courier_name or "-"}</td><td>{state_lbl.get(b.x_state, "-")}</td></tr>'
                    )
                html_parts.append('</tbody></table>')

            html_parts.append('</div>')
            wiz.write({
                'x_name': f'تقرير الصادرة والواردة ({d_from} إلى {d_to})',
                'x_report_html': ''.join(html_parts),
            })
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'x_corr_report_wizard',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }
