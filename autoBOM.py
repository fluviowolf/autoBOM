import csv
import io
import os
import re
import tkinter as tk
import xml.etree.ElementTree as ET
import zipfile
from tkinter import filedialog


# Map XML paths to CSV column names. Add or edit entries here; paths not
# listed keep their XML path as the column name. Attributes use .@name.
# For example: 'implant.name': 'Implant Name',
#              'implant.name.@len': 'Implant Name Length',
XML_TO_CSV_COLUMNS = {
	'source'                            :       None,
	'object'                            :       None,
    'object_name'                       :       'Tooth Number',
	'implant.*'                         :       None,
	'implant.MANUFACTURER_NAME'         :       'Implant OEM',
	'implant.MODEL_NAME'                :       'Implant Model',
	'implant.IMPLANT_ORIGINAL_NAME'     :       'Implant Name',
	'implant.IMPLANT_SELLING_CODE'      :       'Implant SKU/PN/REF',
	'abutment.*'                        :       None,
	'abutment.MANUFACTURER_NAME'        :       'Abutment OEM',
	'abutment.MODEL_NAME'               :       'Abutment Model',
	'abutment.NAME'                     :       'Abutment Name',
	'abutment.ABUTMENT_SELLING_CODE'    :       'Abutment SKU/PN/REF',
	'sleeve_info.*'                     :       None,
	'sleeve_info.SLEEVE_MANUFACTURER'   :       'Sleeve OEM',
	'sleeve_info.SLEEVE_MODEL'          :       'Sleeve Model',
	'sleeve_info.SLEEVE_SELLING_CODE'   :       'Sleeve SKU/PN/REF',
}


def csv_column_name(key):
	"""Resolve a key to its CSV column, suppressing non-model implant properties."""
	if key in XML_TO_CSV_COLUMNS:
		return XML_TO_CSV_COLUMNS[key]
	if key.startswith(('implant.', 'abutment.', 'sleeve_info.')):
		return None
	return key


def local_name(tag):
	return tag.rsplit('}', 1)[-1]


def parse_length_prefixed_mobile(data):
	"""Parse the tag-and-byte-length format used by some .mobile files."""
	tag_pattern = re.compile(rb'<(/?)([A-Za-z_][A-Za-z_0-9]*)(?:\s+len=(\d+))?\s*>')
	root = ET.Element('mobile')
	stack = [root]
	position = 0
	skipped_streams = 0
	while position < len(data):
		while position < len(data) and data[position] in b' \t\r\n':
			position += 1
		if position == len(data) or (position == len(data) - 1 and data[position] == 0):
			break
		match = tag_pattern.match(data, position)
		if not match:
			raise ValueError(f"invalid tag at byte {position}")
		closing, raw_name, length = match.groups()
		name = raw_name.decode('ascii')
		if closing:
			if length is not None or len(stack) == 1 or stack[-1].tag != name:
				raise ValueError(f"unexpected closing tag {name} at byte {position}")
			stack.pop()
			position = match.end()
		elif length is None:
			element = ET.SubElement(stack[-1], name)
			stack.append(element)
			position = match.end()
		else:
			end = match.end() + int(length)
			end_tag = b'</' + raw_name + b'>'
			if data[end:end + len(end_tag)] != end_tag:
				raise ValueError(f"invalid length or closing tag for {name} at byte {position}")
			if name.lower() == 'filestream':
				skipped_streams += 1
			elif name.lower() == 'object_name' or any(
				element.tag.lower() in ('implant', 'abutment', 'sleeve_info')
				for element in stack
			):
				value = data[match.end():end]
				try:
					text = value.decode('utf-8')
				except UnicodeDecodeError:
					text = value.decode('cp1252')
				element = ET.SubElement(stack[-1], name, {'len': length.decode('ascii')})
				element.text = text
			position = end + len(end_tag)
	if len(stack) != 1:
		raise ValueError(f"unclosed tag {stack[-1].tag}")
	return root, skipped_streams


def extract_mobile(data, location, rows):
	"""Extract one CSV row per object from a .mobile document."""
	try:
		try:
			root = ET.fromstring(data)
		except ET.ParseError:
			if not re.search(rb'<[A-Za-z_][A-Za-z_0-9]*\s+len=\d+\s*>', data):
				raise
			root, skipped_streams = parse_length_prefixed_mobile(data)
			if skipped_streams:
				print(f"Skipped {skipped_streams} binary file streams in {location}.")
	except (ET.ParseError, ValueError) as error:
		print(f"Could not parse {location}: {error}")
		return

	def add_property(row, key, value):
		if key in row:
			index = 2
			while f'{key}_{index}' in row:
				index += 1
			key = f'{key}_{index}'
		row[key] = value

	def collect(element, prefix, row):
		for name, value in element.attrib.items():
			add_property(row, f'{prefix}.@{local_name(name)}', value)
		text = (element.text or '').strip()
		if text:
			add_property(row, prefix, text)
		for child in element:
			collect(child, f'{prefix}.{local_name(child.tag)}', row)

	for obj in root.iter():
		object_name = local_name(obj.tag)
		if not re.fullmatch(r'object_\d+', object_name, re.IGNORECASE):
			continue
		object_name_element = next(
			(child for child in obj.iter() if local_name(child.tag).lower() == 'object_name'),
			None,
		)
		row = {
			'object_name': (object_name_element.text or '').strip() if object_name_element is not None else '',
			'source': location,
			'object': object_name,
		}
		for child in obj.iter():
			name = local_name(child.tag)
			if name.lower() in ('implant', 'abutment', 'sleeve_info'):
				collect(child, name.lower(), row)
		rows.append(row)


def search_zip(archive, location, rows):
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
					with zipped.open(entry) as mobile:
						extract_mobile(mobile.read(), entry_location, rows)
				elif name.endswith('.zip'):
					with zipped.open(entry) as nested:
						if search_zip(io.BytesIO(nested.read()), entry_location, rows):
							found = True
	except (OSError, zipfile.BadZipFile, RuntimeError) as error:
		print(f"Could not search {location}: {error}")
	return found


def main():
	root = tk.Tk()
	root.withdraw()
	try:
		directory = filedialog.askdirectory(title='Select a directory')
		if not directory:
			print('No directory selected.')
			return

		rows = []
		found = False
		for current, _, files in os.walk(
			directory, onerror=lambda error: print(f"Could not search directory: {error}")
		):
			for filename in files:
				path = os.path.join(current, filename)
				if filename.lower().endswith('.mobile'):
					print(f"Found: {path}")
					found = True
					try:
						with open(path, 'rb') as mobile:
							extract_mobile(mobile.read(), path, rows)
					except OSError as error:
						print(f"Could not read {path}: {error}")
				elif filename.lower().endswith('.zip'):
					if search_zip(path, path, rows):
						found = True

		if not found:
			print('No .mobile files found.')
		elif not rows:
			print('No object rows extracted; check any errors reported above.')
		else:
			directory_name = os.path.basename(os.path.normpath(directory))
			output = os.path.join(directory, f'{directory_name}_BOM.csv')
			columns = list(dict.fromkeys(
				csv_column_name(key)
				for row in rows
				for key in row
				if csv_column_name(key) is not None
			))
			csv_rows = [
				{
					csv_column_name(key): value
					for key, value in row.items()
					if csv_column_name(key) is not None
				}
				for row in rows
			]
			try:
				with open(output, 'w', newline='', encoding='utf-8-sig') as csv_file:
					writer = csv.DictWriter(csv_file, fieldnames=columns)
					writer.writeheader()
					writer.writerows(csv_rows)
				print(f"Saved: {output}")
			except OSError as error:
				print(f"Could not write {output}: {error}")
	finally:
		root.destroy()


if __name__ == '__main__':
	main()
