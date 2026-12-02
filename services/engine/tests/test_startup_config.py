import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pydantic import ValidationError
from src.config import Settings
from src.main import app


class StartupSettingsTests(unittest.TestCase):
    def test_requires_credentials(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValidationError):
                Settings(_env_file=None)

    def test_rejects_blank_credentials(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValidationError):
                Settings(_env_file=None, gemini_api_key=' ', agency_secret_key='key')

    def test_accepts_valid_configuration(self):
        with patch.dict(os.environ, {}, clear=True):
            config = Settings(_env_file=None, gemini_api_key='gemini-test', agency_secret_key='agency-test')
        self.assertEqual(config.max_concurrent_agents, 3)

    def test_rejects_non_positive_limit(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValidationError):
                Settings(_env_file=None, gemini_api_key='gemini-test', agency_secret_key='agency-test', max_concurrent_agents=0)

    def test_startup_loads_dotenv_and_shared_auth_key(self):
        async def start():
            async with app.router.lifespan_context(app):
                self.assertEqual(app.state.settings.agency_secret_key, 'agency-test')
                self.assertEqual(os.environ.get('AGENCY_SECRET_KEY'), 'agency-test')

        with tempfile.TemporaryDirectory() as directory:
            env_path = Path(directory) / '.env'
            env_path.write_text('GEMINI_API_KEY=gemini-test\nAGENCY_SECRET_KEY=agency-test\n')
            with patch.dict(os.environ, {}, clear=True), patch('src.config.ENV_FILE', env_path):
                asyncio.run(start())

    def test_startup_rejects_invalid_configuration(self):
        async def start():
            async with app.router.lifespan_context(app):
                self.fail('Startup did not reject missing credentials')

        with tempfile.TemporaryDirectory() as directory:
            env_path = Path(directory) / 'missing.env'
            with patch.dict(os.environ, {}, clear=True), patch('src.config.ENV_FILE', env_path), patch('src.config.Settings', side_effect=ValidationError.from_exception_data('Settings', [])):
                with self.assertRaisesRegex(RuntimeError, 'Configuracao invalida'):
                    asyncio.run(start())

if __name__ == '__main__':
    unittest.main()
