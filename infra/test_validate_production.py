import tempfile
import unittest
from pathlib import Path
from validate_production import validate

class BillingValidationTests(unittest.TestCase):
    def check(self, **overrides):
        values = dict(STUDIO_PAYMENT_INITIALIZATION_ENABLED="false",
                      STUDIO_PAYMENT_VERIFICATION_ENABLED="false",
                      STUDIO_ENFORCE_GENERATION_CREDITS="false",
                      GENERATION_QUEUE_ENABLED="false")
        values.update(overrides)
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/"env"
            path.write_text("\n".join(f"{k}={v}" for k,v in values.items()))
            return validate(path)

    def test_disabled_billing_needs_no_secret(self):
        self.assertFalse(any("STUDIO_PAYSTACK" in e or "Checkout requires" in e for e in self.check()))

    def test_checkout_requires_complete_flow(self):
        errors = self.check(STUDIO_PAYMENT_INITIALIZATION_ENABLED="true")
        self.assertTrue(any("Checkout requires" in e for e in errors))
        self.assertTrue(any("STUDIO_PAYSTACK_SECRET_KEY" in e for e in errors))
        self.assertTrue(any("STUDIO_CHECKOUT_AMOUNT_KOBO" in e for e in errors))

    def test_invalid_flag(self):
        self.assertTrue(any("STUDIO_ENFORCE_GENERATION_CREDITS" in e for e in self.check(STUDIO_ENFORCE_GENERATION_CREDITS="yes")))

    def test_invalid_entitlement(self):
        self.assertTrue(any("STUDIO_CHECKOUT_GENERATION_SECONDS" in e for e in self.check(STUDIO_PAYMENT_INITIALIZATION_ENABLED="true", STUDIO_CHECKOUT_GENERATION_SECONDS="0")))

if __name__ == "__main__":
    unittest.main()
