from odoo import models


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def _run_fifo_vacuum(self, company=None):
        # El vacio FIFO solo tiene sentido en costeo FIFO/AVCO; con costo
        # estandar recorre todas las capas negativas historicas sin corregir valor.
        products = self.filtered(lambda p: p.cost_method in ('fifo', 'average'))
        if not products:
            return
        return super(ProductProduct, products)._run_fifo_vacuum(company)
