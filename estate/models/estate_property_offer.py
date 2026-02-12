from odoo import fields, models, api
from datetime import timedelta
from odoo.exceptions import UserError, ValidationError
from odoo.tools.translate import _


class EstatePropertyOffer(models.Model):
    _name = "estate.property.offer"
    _description = "Property Offer"
    _order = "price desc"

    price = fields.Float()
    
    status = fields.Selection(
        [
            ("accepted", "Accepted"),
            ("refused", "Refused"),
        ],
        copy=False
    )

    partner_id = fields.Many2one(
        "res.partner",
        required=True
    )

    property_id = fields.Many2one(
        "estate.property",
        required=True
    )

    validity = fields.Integer(default=7)
    date_deadline = fields.Date(
        compute="_compute_date_deadline",
        inverse="_inverse_date_deadline",
        store=True
    )

    @api.depends("create_date", "validity")
    def _compute_date_deadline(self):
        for offer in self:
            # create_date may be empty before record is saved
            base_date = offer.create_date.date() if offer.create_date else fields.Date.today()
            offer.date_deadline = base_date + timedelta(days=offer.validity or 0)

    def _inverse_date_deadline(self):
        for offer in self:
            base_date = offer.create_date.date() if offer.create_date else fields.Date.today()
            if offer.date_deadline:
                offer.validity = (offer.date_deadline - base_date).days
            else:
                offer.validity = 0
    
    def action_accept(self):
        for offer in self:

            property_record = offer.property_id

            # Check if another offer already accepted
            accepted_offers = property_record.offer_ids.filtered(
                lambda o: o.status == "accepted"
            )

            if accepted_offers:
                raise UserError("Only one offer can be accepted per property.")

            offer.status = "accepted"

            # Update property
            property_record.selling_price = offer.price
            property_record.buyer_id = offer.partner_id.id

            # Update property state
            property_record.state = "offer_accepted"

        return True


    def action_refuse(self):
        for offer in self:
            if offer.status == "accepted":
                raise UserError("You cannot refuse an already accepted offer.")
            offer.status = "refused"

        return True
    
    @api.model_create_multi
    def create(self, vals_list) :
        for vals in vals_list:
            property_id = vals.get("property_id")
            price = vals.get("price")

            if property_id and price is not None:
                prop = self.env["estate.property"].browse(property_id)

                # Check: lower than existing best offer
                existing_prices = prop.offer_ids.mapped("price")  # offer_ids must exist in your property model
                if existing_prices and price < max(existing_prices):
                    raise ValidationError(_("You cannot create an offer lower than an existing offer."))

                # Update property state
                # Only if it makes sense (optional safety)
                if prop.state == "new":
                    prop.state = "offer_received"

        return super().create(vals_list)