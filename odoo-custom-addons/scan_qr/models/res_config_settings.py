from odoo import api, fields, models

CTACTE_PENDING_PAYMENT_POPUP_PARAM = 'scan_qr.ctacte_pending_payment_popup'


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    scan_qr_ctacte_pending_payment_popup = fields.Boolean(
        string='Popup de cuenta corriente (CTACTE)',
        config_parameter=CTACTE_PENDING_PAYMENT_POPUP_PARAM,
        default=True,
        help='Muestra el aviso de pedidos pendientes de pago al seleccionar '
             'un cliente o al confirmar un pedido por cuenta corriente.',
    )

    @api.model
    def get_values(self):
        res = super().get_values()
        params = self.env['ir.config_parameter'].sudo()
        res['scan_qr_ctacte_pending_payment_popup'] = (
            params.get_param(CTACTE_PENDING_PAYMENT_POPUP_PARAM, 'True') == 'True')
        return res

    def set_values(self):
        res = super().set_values()
        self.env['ir.config_parameter'].sudo().set_param(
            CTACTE_PENDING_PAYMENT_POPUP_PARAM,
            str(bool(self.scan_qr_ctacte_pending_payment_popup)))
        return res
