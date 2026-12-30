import unittest

from lessonObj import Lesson, format_weeks, merge_lessons


def lesson(*units, weeks=range(6, 13)):
    mask = ''.join('1' if week in weeks else '0' for week in range(21))
    info = ['', 'c1', '信息检索与利用', 'r1', '10302(将军路)', mask]
    return Lesson([{'name': '教师甲'}], info, [(0, unit - 1) for unit in units])


class WeekRangeTests(unittest.TestCase):
    def test_continuous_and_sparse_weeks(self):
        for weeks, expected in [
            (range(3, 15), '3-14'),
            ([5, 7, 8, *range(10, 19)], '5,7-8,10-18'),
            ([1, 3, 5, 7], '1,3,5,7'),
            ([6], '6'),
            ([], ''),
        ]:
            with self.subTest(weeks=weeks):
                self.assertEqual(format_weeks(weeks), expected)

    def test_print_and_calendar_descriptions_keep_actual_weeks(self):
        weeks = [5, 7, 8, *range(10, 19)]
        course = lesson(3, 4, weeks=weeks)
        self.assertIn('第5,7-8,10-18周', str(course))
        self.assertIn('上课周次：5,7-8,10-18', course.output_description(7))
        self.assertIn('当前周次：7', course.output_description(7))
        self.assertEqual(course.vaildWeeks, weeks)


class MergeLessonTests(unittest.TestCase):
    def test_evening_fragments_in_either_order(self):
        for fragments in [[lesson(11), lesson(9, 10)], [lesson(9, 10), lesson(11)],
                          [lesson(10), lesson(11), lesson(9)]]:
            with self.subTest(fragments=[part.course_unit for part in fragments]):
                merged, = merge_lessons(fragments)
                self.assertEqual(merged.course_unit, ['9', '10', '11'])
                self.assertIn('星期一 第9,10,11节', merged.str_for_print)
                self.assertEqual(merged.vaildWeeks, list(range(6, 13)))

    def test_keeps_original_inputs_and_order_of_unrelated_courses(self):
        early, other, late = lesson(10, 9), lesson(1, 2), lesson(11)
        other.courseId = 'c2'
        merged, unchanged = merge_lessons([late, other, early])
        self.assertEqual(merged.course_unit, ['9', '10', '11'])
        self.assertEqual(unchanged.courseId, 'c2')
        self.assertEqual(early.course_unit, ['10', '9'])
        self.assertEqual(late.course_unit, ['11'])

    def test_distinct_sessions_stay_separate(self):
        for attr, value in [
            ('courseId', 'c2'), ('courseName', '信息安全'), ('roomId', 'r2'),
            ('roomName', '10303(将军路)'), ('teacherName', ['教师乙']),
            ('day_of_week', '2'), ('vaildWeeks', [6, 8, 10, 12]),
            ('task_id', 't2'), ('teaching_class', '02'),
            ('group_id', 'g2'), ('teacher_ids', ('p2',)),
        ]:
            with self.subTest(attr=attr):
                first, second = lesson(9, 10), lesson(11)
                setattr(second, attr, value)
                self.assertEqual(len(merge_lessons([first, second])), 2)

    def test_only_merge_the_same_experiment_item(self):
        first, second, third = lesson(9), lesson(10), lesson(11)
        first.experiment = second.experiment = ('信息检索与利用', '实验一')
        third.experiment = ('信息检索与利用', '实验二')
        merged = merge_lessons([first, second, third])
        self.assertEqual([part.course_unit for part in merged], [['9', '10'], ['11']])

    def test_no_merge_across_breaks_gaps_or_overlaps(self):
        for first, second in [((3, 4), (5, 6)), ((7, 8), (9, 10)),
                              ((9,), (11,)), ((1, 2), (2, 3))]:
            with self.subTest(first=first, second=second):
                self.assertEqual(len(merge_lessons([lesson(*first), lesson(*second)])), 2)

    def test_existing_long_session_is_not_split(self):
        course, = merge_lessons([lesson(3, 4, 5, 6)])
        self.assertEqual(course.course_unit, ['3', '4', '5', '6'])
