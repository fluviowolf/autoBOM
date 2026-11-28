import io
import os
import tkinter as tk
import zipfile
from tkinter import filedialog


def search_zip(archive, location):
	"""Find .mobile files in an archive, including nested archives."""
	found = False
	try:
		with zipfile.ZipFile(archive) as zipped:
			for entry in zipped.infolist():
				if entry.is_dir():
					continue
				name = entry.filename.lower()
				entry_location = f"{location}!/{entry.filename}"
				if name.endswith('.mobile'):
					print(f"Found: {entry_location}")
					found = True
				elif name.endswith('.zip'):
					with zipped.open(entry) as nested:
						if search_zip(io.BytesIO(nested.read()), entry_location):
							found = True
	except (OSError, zipfile.BadZipFile, RuntimeError) as error:
		print(f"Could not search {location}: {error}")
	return found


def main():
	root = tk.Tk()
	root.withdraw()
	try:
		directory = filedialog.askdirectory(title='Select a directory')
	finally:
		root.destroy()

	if not directory:
		print('No directory selected.')
		return

	found = False
	for current, _, files in os.walk(
		directory, onerror=lambda error: print(f"Could not search directory: {error}")
	):
		for filename in files:
			path = os.path.join(current, filename)
			if filename.lower().endswith('.mobile'):
				print(f"Found: {path}")
				found = True
			elif filename.lower().endswith('.zip'):
				if search_zip(path, path):
					found = True

	if not found:
		print('No .mobile files found.')


if __name__ == '__main__':
	main()
