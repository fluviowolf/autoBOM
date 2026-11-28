import importlib.machinery
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock


path = Path(__file__).with_name('autoBOM_launcher.pyw')
loader = importlib.machinery.SourceFileLoader('autoBOM_launcher', str(path))
spec = importlib.util.spec_from_loader(loader.name, loader)
launcher = importlib.util.module_from_spec(spec)
loader.exec_module(launcher)


class LauncherTests(unittest.TestCase):
	def run_launcher(self, app):
		root = mock.Mock()
		with (
			mock.patch.object(launcher.tk, 'Tk', return_value=root),
			mock.patch.object(launcher.messagebox, 'showinfo') as info,
			mock.patch.object(launcher.messagebox, 'showwarning') as warning,
			mock.patch.object(launcher.messagebox, 'showerror') as error,
			mock.patch.dict(sys.modules, {'autoBOM': app}),
		):
			launcher.main()
		root.destroy.assert_called_once()
		return info, warning, error

	def test_success_shows_output(self):
		app = types.SimpleNamespace(main=lambda: print('Saved: test.xlsx'))
		info, warning, error = self.run_launcher(app)
		info.assert_called_once()
		self.assertIn('Saved: test.xlsx', info.call_args.args[1])
		warning.assert_not_called()
		error.assert_not_called()

	def test_reported_errors_show_warning(self):
		app = types.SimpleNamespace(main=lambda: print('Could not parse input'))
		info, warning, error = self.run_launcher(app)
		warning.assert_called_once()
		info.assert_not_called()
		error.assert_not_called()

	def test_unexpected_error_is_visible(self):
		def fail():
			raise RuntimeError('test failure')
		info, warning, error = self.run_launcher(types.SimpleNamespace(main=fail))
		error.assert_called_once()
		self.assertIn('RuntimeError: test failure', error.call_args.args[1])
		info.assert_not_called()
		warning.assert_not_called()


if __name__ == '__main__':
	unittest.main()
