"""从南航教务系统的课表脚本提取课程，不执行页面中的 JavaScript。"""
import logging
import re

import demjson3

from lessonObj import Lesson, merge_lessons


_ACTIVITY = re.compile(r'\bnew\s+TaskActivity\s*\(')
_INDEX = re.compile(r'\bindex\s*=\s*(\d+)\s*\*\s*unitCount\s*\+\s*(\d+)\s*;')
_TEACHERS = re.compile(r'\b(teachers|actTeachers)\s*=\s*(\[.*?\])\s*;', re.S)
# 只接受课表使用的字面量、变量和教师列表的 join 表达式。引号内的逗号不是分隔符。
_ARG = re.compile(r"""\s*("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|"""
                  r"""actTeacher(?:Id|Name)\.join\(\s*['"],['"]\s*\)|\w+)\s*([,)])""")


def _arguments(script, pos):
    args = []
    while True:
        match = _ARG.match(script, pos)
        if not match:
            raise ValueError('无法识别 TaskActivity 课程参数')
        value, sep = match.groups()
        if value[0] in ("'", '"'):
            value = demjson3.decode(value)
        elif value == 'null':
            value = ''
        args.append(value)
        pos = match.end()
        if sep == ')':
            return args, pos


def _sessions(cells, count):
    """按原始格号检测间断，再去掉 13 格布局中的两个午休占位。"""
    if count not in (11, 13) or not cells:
        raise ValueError('无法识别课表节次，请检查 unitCount 和 index')
    session = []
    for day, slot in sorted(set((int(d), int(s)) for d, s in cells)):
        if day > 6 or slot >= count:
            raise ValueError('课表星期或节次超出范围')
        if count == 13 and slot in (4, 5):
            logging.warning('忽略课表中的午休占位格（星期%d，第%d格）', day + 1, slot + 1)
            continue
        if session and (day != last_day or slot != last_slot + 1):
            yield session
            session = []
        period = slot - 2 if count == 13 and slot >= 6 else slot
        session.append((day, period))
        last_day, last_slot = day, slot
    if session:
        yield session


def parse_lessons(script):
    count = re.search(r'\bunitCount\s*=\s*(\d+)', script)
    activities = list(_ACTIVITY.finditer(script))
    lessons = []
    previous = 0
    for i, activity in enumerate(activities):
        arrays = dict(_TEACHERS.findall(script, previous, activity.start()))
        teachers = demjson3.decode(arrays.get('actTeachers', arrays.get('teachers', '[]')))
        args, previous = _arguments(script, activity.end())
        # 2026 年公开样本在课程名之后增加了实验课程名，周次首位表示第一周。
        if len(args) not in (13, 14):
            raise ValueError('不支持的 TaskActivity 参数个数：{}'.format(len(args)))
        modern = len(args) == 14
        exp_name = args.pop(4) if modern else ''
        _, _, course_id, name, room_id, room, weeks, task, _, _, item, group, cls = args
        if not re.fullmatch('[01]+', weeks):
            raise ValueError('无法识别课表周次')
        # Lesson 沿用旧格式，从下标 1 开始读取第一周。
        info = [None, course_id, name, room_id, room, '0' + weeks if modern else weeks]
        stop = activities[i + 1].start() if i + 1 < len(activities) else len(script)
        cells = _INDEX.findall(script, previous, stop)
        unit_count = int(count.group(1)) if count else (13 if modern else 11)
        for session in _sessions(cells, unit_count):
            lesson = Lesson(teachers, info, session)
            lesson.teacher_ids = tuple(t.get('id') for t in teachers)
            lesson.task_id = task
            lesson.teaching_class = cls
            lesson.group_id = group
            lesson.experiment = (exp_name, item)
            lessons.append(lesson)
    return merge_lessons(lessons)
