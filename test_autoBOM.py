import contextlib
import io
import unittest
import zipfile

import autoBOM


class MobileExtractionTests(unittest.TestCase):
	def test_standard_xml_still_extracts_properties(self):
		rows = []
		autoBOM.extract_mobile(
			b'<root><object_1><implant><name code="x">Example</name></implant></object_1></root>',
			'example.mobile', rows,
		)
		self.assertEqual(rows, [{
			'source': 'example.mobile',
			'object': 'object_1',
			'implant.name.@code': 'x',
			'implant.name': 'Example',
		}])

	def test_length_prefixed_values_and_binary_stream_inside_zip(self):
		stream = b'\x00<OBJECT_99><IMPLANT>fake</IMPLANT></OBJECT_99>'
		data = (
			b'<PROJECT_SCREENSHOT len=1>\x81</PROJECT_SCREENSHOT>'
			b'<COLLECTION><OBJECT_0><IMPLANT><NAME len=3>A\xb0B</NAME>'
			b'<NAME len=2>OK</NAME></IMPLANT><SLEEVE_INFO><FILE>'
			b'<FileStream len=' + str(len(stream)).encode('ascii') + b'>' + stream
			+ b'</FileStream></FILE></SLEEVE_INFO></OBJECT_0></COLLECTION>\r\n\x00'
		)
		archive = io.BytesIO()
		with zipfile.ZipFile(archive, 'w') as zipped:
			zipped.writestr('example.mobile', data)
		archive.seek(0)
		rows = []
		with contextlib.redirect_stdout(io.StringIO()) as output:
			found = autoBOM.search_zip(archive, 'example.zip', rows)
		self.assertTrue(found)
		self.assertEqual(len(rows), 1)
		self.assertEqual(rows[0]['implant.NAME'], 'A\u00b0B')
		self.assertEqual(rows[0]['implant.NAME_2'], 'OK')
		self.assertEqual(rows[0]['implant.NAME.@len'], '3')
		self.assertFalse(any('FileStream' in key for key in rows[0]))
		self.assertIn('Skipped 1 binary file streams', output.getvalue())

	def test_bad_length_does_not_return_partial_rows(self):
		rows = []
		data = b'<OBJECT_0><IMPLANT><NAME len=5>ABC</NAME></IMPLANT></OBJECT_0>'
		with contextlib.redirect_stdout(io.StringIO()) as output:
			autoBOM.extract_mobile(data, 'bad.mobile', rows)
		self.assertEqual(rows, [])
		self.assertIn('invalid length or closing tag', output.getvalue())

	def test_malformed_xml_reports_error(self):
		rows = []
		with contextlib.redirect_stdout(io.StringIO()) as output:
			autoBOM.extract_mobile(b'<root><object_1></root>', 'bad.mobile', rows)
		self.assertEqual(rows, [])
		self.assertIn('Could not parse bad.mobile', output.getvalue())


if __name__ == '__main__':
	unittest.main()
