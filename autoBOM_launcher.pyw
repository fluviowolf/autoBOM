"""Windowed entry point for the Windows batch launcher."""

import contextlib
import io
import traceback
import tkinter as tk
from tkinter import messagebox


def main():
	root = tk.Tk()
	root.withdraw()
	output = io.StringIO()
	error = None
	try:
		with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
			try:
				import autoBOM
				autoBOM.main()
			except ModuleNotFoundError as exception:
				if exception.name == 'openpyxl':
					error = (
						"The Python environment used by the launcher does not have openpyxl installed.\n"
						"Install openpyxl in that environment, then try again."
					)
				else:
					error = traceback.format_exc()
			except Exception:
				error = traceback.format_exc()

		log = output.getvalue().strip()
		if error:
			messagebox.showerror('autoBOM error', '\n\n'.join(filter(None, (error, log))), parent=root)
		elif log:
			if any(line.startswith(('Could not ', 'No object rows extracted')) for line in log.splitlines()):
				messagebox.showwarning('autoBOM completed with warnings', log, parent=root)
			else:
				messagebox.showinfo('autoBOM', log, parent=root)
	finally:
		root.destroy()


if __name__ == '__main__':
	main()
