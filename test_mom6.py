import os
import tempfile
import unittest
import warnings

import nmltab


class TestMOM6Blocks(unittest.TestCase):
    def read(self, *inputs):
        with tempfile.TemporaryDirectory() as directory:
            paths = []
            for i, content in enumerate(inputs):
                path = os.path.join(directory, 'MOM_input_{}'.format(i))
                with open(path, 'w') as f:
                    f.write(content)
                paths.append(path)
            with warnings.catch_warnings():
                warnings.filterwarnings('ignore', message='.*not a namelist file.*')
                return nmltab.nmldict(paths)

    def test_parameters_in_different_blocks_do_not_overwrite_each_other(self):
        data, = self.read("""VISC = 1
            KPP%  ! begin
            VISC = 2
            %KPP
            MLE%
            VISC = 3
            %MLE
            LABEL = 'KPP% is text'
        """).values()
        self.assertEqual(data['mom6']['visc'], 1)
        self.assertEqual(data['mom6_kpp']['visc'], 2)
        self.assertEqual(data['mom6_mle']['visc'], 3)
        self.assertEqual(data['mom6']['label'], 'KPP% is text')

    def test_nested_reopened_and_inline_blocks(self):
        data, = self.read("""Outer%
            Inner%
            VALUE = 1
            %Inner
            VALUE = 2
            %Outer
            OUTER%
            #override VALUE = 3
            %OUTER
            Outer%Second = 4
        """).values()
        self.assertEqual(data['mom6_outer__inner']['value'], 1)
        self.assertEqual(data['mom6_outer']['value'], 3)
        self.assertEqual(data['mom6_outer']['second'], 4)

    def test_diff_detects_only_the_changed_block(self):
        inputs = self.read(*['KPP%\nA = {}\n%KPP\nA = 5\n'.format(i) for i in (1, 2)])
        diff = nmltab.nmldiff(inputs)
        self.assertEqual([list(d) for d in diff.values()], [['mom6_kpp'], ['mom6_kpp']])
        self.assertEqual([d['mom6_kpp']['a'] for d in diff.values()], [1, 2])

    def test_empty_block_does_not_create_a_group(self):
        data, = self.read('CONVECTION%\n%CONVECTION\nA = 1\n').values()
        self.assertEqual(list(data), ['mom6'])

    def test_ambiguous_group_names_do_not_silently_merge(self):
        with self.assertRaises(ValueError):
            self.read('OUTER__INNER%A = 1\nOUTER%INNER%A = 2\n')

    def test_unbalanced_markers(self):
        for content in ('%KPP\n', 'KPP%\nA = 1\n%MLE\n', 'KPP%\nA = 1\n'):
            with self.subTest(content=content), self.assertRaises(ValueError):
                self.read(content)

    def test_fortran_namelist_is_unchanged(self):
        data, = self.read("&physics\n label='KPP%'\n/\n").values()
        self.assertEqual(data['physics']['label'], 'KPP%')


if __name__ == '__main__':
    unittest.main()
