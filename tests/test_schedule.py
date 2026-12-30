import io
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import mock_open, patch

from icalendar import Calendar
from openpyxl import load_workbook

from generateICS import create_ics
from generateXLSX import create_xls
from getClassSchedule import exportCourseTable, parseCourseTable
from scheduleParser import parse_lessons


START = datetime(2026, 3, 2)


def activity(*cells, modern=False, weeks='011', name='课程甲', task='42', group='A'):
    extra = '"实验课", ' if modern else ''
    return f"""
    var teachers = [];
    var actTeachers = [{{id:1,name:"教师甲",lab:false}},{{id:2,name:"教师乙",lab:false}}];
    activity = new TaskActivity(
        actTeacherId.join(','), actTeacherName.join(','), "100", "{name}",
        {extra}"548", "10302(将军路)", "{weeks}", "{task}", null, assistantName,
        "", "{group}", "班级一,班级二");
    """ + ''.join(f'index = {day} * unitCount + {slot};\n' for day, slot in cells)


def parse(html):
    with redirect_stdout(io.StringIO()):
        return parseCourseTable(SimpleNamespace(text=html))


def events(lessons):
    return Calendar.from_ical(create_ics(lessons, START).to_ical()).walk('VEVENT')


def worksheet(lessons):
    buf = io.BytesIO()
    create_xls(lessons, '2026', '1', 'sample').save(buf)
    return load_workbook(buf)['classTable']


class ScheduleTests(unittest.TestCase):
    def test_legacy_evening_round_trip(self):
        weeks = '000000111111100'
        script = activity((0, 10), weeks=weeks) + activity((0, 8), (0, 9), weeks=weeks)
        lessons = parse('<div id="ExportA"><div>所属班级: TEST 实践周：无</div>'
                        '<script>' + script + '</script></div>')
        lesson, = lessons
        self.assertEqual(lesson.teacherName, ['教师甲', '教师乙'])
        self.assertEqual(lesson.course_unit, ['9', '10', '11'])
        items = events(lessons)
        self.assertEqual(len(items), 7)
        for week, event in enumerate(items, 6):
            monday = START + timedelta(weeks=week - 1)
            self.assertEqual(event.decoded('DTSTART').replace(tzinfo=None),
                             monday.replace(hour=18, minute=45))
            self.assertEqual(event.decoded('DTEND').replace(tzinfo=None),
                             monday.replace(hour=21, minute=25))
            self.assertIn('上课周次：6-12', str(event['DESCRIPTION']))
        sheet = worksheet(lessons)
        self.assertIn('B11:B13', sheet.merged_cells)
        self.assertIn('第6-12周', sheet['B11'].value)
        with patch('builtins.open', mock_open()) as output, redirect_stdout(io.StringIO()):
            exportCourseTable(lessons, [], '2026', '1', 'sample')
        text = ''.join(c.args[0] for c in output().write.call_args_list)
        self.assertIn('第6-12周\n星期一 第9,10,11节', text)
        self.assertNotIn('No.2', text)

    def test_modern_script_without_personal_details(self):
        script = 'var unitCount = 13;' + activity(
            (2, 6), (2, 7), modern=True, weeks='00111111011111', name='甲, 乙 (一)')
        lesson, = parse('<script>' + script + '</script>')
        self.assertEqual(lesson.courseName, '甲, 乙 (一)')
        self.assertEqual(lesson.roomName, '10302(将军路)')
        self.assertEqual(lesson.teaching_class, '班级一,班级二')
        self.assertEqual(lesson.course_unit, ['5', '6'])
        self.assertEqual(lesson.day_of_week, '3')
        self.assertIn('第3-8,10-14周', str(lesson))
        self.assertEqual([e.decoded('DTSTART').date() for e in events([lesson])],
                         [(START + timedelta(weeks=w - 1, days=2)).date()
                          for w in range(3, 15) if w != 9])

    def test_first_week_and_last_period(self):
        for modern, slot, weeks in [(True, 12, '100'), (False, 10, '010')]:
            lesson, = parse_lessons(activity((6, slot), modern=modern, weeks=weeks))
            self.assertEqual(lesson.course_unit, ['11'])
            self.assertEqual(lesson.vaildWeeks, [1])
            self.assertEqual(events([lesson])[0].decoded('DTSTART').date(),
                             (START + timedelta(days=6)).date())

    def test_explicit_layout_and_missing_teacher(self):
        script = activity((3, 6)).replace('var actTeachers', 'var unused')
        course, = parse_lessons('var unitCount = 13;' + script)
        self.assertEqual(course.teacherName, [])
        self.assertEqual(course.course_unit, ['5'])

    def test_lunch_gaps_duplicate_cells_and_multiple_days(self):
        with self.assertLogs(level='WARNING'):
            lessons = parse_lessons(activity((1, 1), (0, 8), (0, 3), (0, 4), (0, 5),
                                             (0, 6), (0, 6), modern=True))
        self.assertEqual([(l.day_of_week, l.course_unit) for l in lessons],
                         [('1', ['4']), ('1', ['5']), ('1', ['7']), ('2', ['2'])])

    def test_distinct_groups_and_tasks(self):
        lessons = parse_lessons(activity((0, 0)) + activity((0, 1), group='B')
                                + activity((0, 2), group='B', task='43'))
        self.assertEqual(len(lessons), 3)

    def test_partially_overlapping_weeks_do_not_erase_excel_cells(self):
        lessons = parse_lessons(activity((0, 8), (0, 9), weeks='010') +
                                activity((0, 10), weeks='010') +
                                activity((0, 10), weeks='001', name='课程乙'))
        sheet = worksheet(lessons)
        self.assertIn('B11:B12', sheet.merged_cells)
        self.assertNotIn('课程乙', sheet['B11'].value)
        self.assertIn('课程甲', sheet['B13'].value)
        self.assertIn('课程乙', sheet['B13'].value)

    def test_distinguish_empty_schedule_from_unrelated_page(self):
        self.assertEqual(parse('<script>var table0 = new CourseTable(2026, 91);</script>'), [])
        with self.assertRaises(ValueError):
            parse('<script>var message = "missing";</script>')

    def test_unsupported_data_is_reported(self):
        for script in ['new TaskActivity("x");', activity(), activity((7, 1)),
                       activity((1, 11)), activity((1, 0), weeks='x'),
                       'var unitCount = 12;' + activity((0, 1))]:
            with self.subTest(script=script), self.assertRaises(ValueError):
                parse_lessons(script)
