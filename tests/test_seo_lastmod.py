import unittest
from ci.seo_lastmod import merge_dates, verify_dates

class SeoEditorialDates(unittest.TestCase):
    def test_verified_edit_dates_and_observations_never_use_build_date(self):
        manifest=dict(version=1,groups=[dict(date='2026-12-27',source_commit='a'*40,reason='actual edit',paths=['/','/assets/a/'])])
        obs={'/assets/a/':'2024-01-01','/assets/b/':'2026-12-28','/assets/c/':'2026-12-31','/assets/d/':'not-date'}
        paths=['/','/assets/a/','/assets/b/','/assets/c/','/assets/d/','/terms/']
        expected={'/':'2026-12-27','/assets/a/':'2026-12-27','/assets/b/':'2026-12-28'}
        self.assertEqual(merge_dates(paths,obs,'2026-12-29T00:00:00+00:00',manifest),expected)
        self.assertEqual(merge_dates(paths,obs,'2026-12-30T00:00:00+00:00',manifest),expected)
        self.assertEqual(merge_dates(paths,obs,'2026-12-26T00:00:00+00:00',manifest),{'/assets/a/':'2024-01-01'})
    def test_xml_variants_future_and_floor_check(self):
        origin='https://example.invalid'
        def body(day):
            return ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>'+origin+'/</loc>'
                    +('<lastmod>'+day+'</lastmod>' if day else '')+'</url></urlset>')
        manifest=dict(version=1,groups=[dict(date='2026-12-27',source_commit='a'*40,reason='actual edit',paths=['/'])])
        build='2026-12-29T00:00:00+00:00'
        self.assertEqual(verify_dates(body('2026-12-27'),[body('2026-12-27')],origin,build,manifest),1)
        for bad,variants in ((body(None),[]),(body('2026-12-31'),[]),(body('2026-12-27'),[body('2026-12-28')])):
            with self.assertRaises(ValueError):verify_dates(bad,variants,origin,build,manifest)
