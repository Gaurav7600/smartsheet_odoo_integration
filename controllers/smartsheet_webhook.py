# -*- coding: utf-8 -*-
import base64
import hashlib
import hmac
import json
import logging

from odoo import http, _
from odoo.http import request

_logger = logging.getLogger(__name__)

class SmartsheetWebhookController(http.Controller):
    """
    Webhook endpoint for Smartsheet.
    Handles:
      - Verification challenge via 'Smartsheet-Hook-Challenge'
      - Signature verification via 'Smartsheet-Hmac-SHA256'
      - Event processing (e.g., ROW_UPDATED)
    Route example to provide Smartsheet: https://your.odoo.com/smartsheet/webhook
    """

    @http.route(['/smartsheet/webhook'], type='http', auth='public', methods=['POST', 'GET'], csrf=False)
    def smartsheet_webhook(self, **kwargs):
        # 1) Handle verification challenge (GET or POST with header)
        challenge = request.httprequest.headers.get('Smartsheet-Hook-Challenge')
        if challenge:
            _logger.info("Smartsheet webhook verification challenge received.")
            return challenge

        # 2) Read body safely
        raw = request.httprequest.get_data() or b''
        try:
            payload = json.loads(raw.decode('utf-8') or "{}")
        except Exception:
            payload = {}

        # 3) Validate signature (HMAC-SHA256 of the request body using webhook secret)
        secret = request.env['ir.config_parameter'].sudo().get_param('smartsheet.webhook_secret') or ''
        signature = request.httprequest.headers.get('Smartsheet-Hmac-SHA256')

        if secret and signature:
            digest = hmac.new(secret.encode('utf-8'), raw, hashlib.sha256).digest()
            expected = base64.b64encode(digest).decode('utf-8')
            if not hmac.compare_digest(signature, expected):
                _logger.warning("Smartsheet webhook signature mismatch.")
                return http.Response("Invalid signature", status=400)
        else:
            _logger.warning("Smartsheet webhook without secret/signature; proceeding but insecure.")

        # 4) Process events
        try:
            events = payload.get('events', [])
            # Each event typically has: objectType, eventType/action, id, rowId, sheetId, timestamp, etc.
            for ev in events:
                sheet_id = ev.get('sheetId')
                row_id = ev.get('rowId') or ev.get('id')
                action = ev.get('eventType') or ev.get('action')  # depends on version
                obj_type = ev.get('objectType')

                if obj_type == 'ROW' and action in ('UPDATED', 'CREATED', 'DELETED', 'RESTORED', 'UPDATED_ROW'):
                    request.env['smartsheet.sheet'].sudo()._handle_row_event(sheet_id, row_id, ev)
        except Exception as e:
            _logger.exception("Error processing Smartsheet webhook: %s", e)
            return http.Response("Error", status=500)

        return http.Response("OK", status=200)