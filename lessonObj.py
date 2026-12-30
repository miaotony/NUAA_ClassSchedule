#!/usr/bin/env python3
# -*- coding:utf-8 -*-
"""
lessonObj  课程Lesson类相关属性及方法

@Author: MiaoTony
"""
import re
from collections import defaultdict
from copy import deepcopy


def format_weeks(weeks):
    """只压缩连续周次，保留单双周和停课周之间的间隔。"""
    runs = []
    for week in sorted(set(weeks)):
        if runs and week == runs[-1][-1] + 1:
            runs[-1].append(week)
        else:
            runs.append([week])
    return ','.join(str(run[0]) if len(run) == 1 else '{}-{}'.format(run[0], run[-1])
                    for run in runs)


def merge_lessons(lessons):
    """合并同一教学任务的相邻片段，不修改原始课表或跨午休、晚餐拼接。"""
    groups = defaultdict(list)
    for index, original in enumerate(lessons):
        lesson = deepcopy(original)
        lesson.course_unit.sort(key=int)
        key = (lesson.courseId, lesson.courseName, lesson.roomId, lesson.roomName,
               tuple(lesson.teacherName), lesson.day_of_week, tuple(lesson.vaildWeeks),
               getattr(lesson, 'task_id', None), getattr(lesson, 'teaching_class', None),
               getattr(lesson, 'group_id', None), getattr(lesson, 'teacher_ids', None),
               getattr(lesson, 'experiment', None))
        groups[key].append((index, lesson))

    # 教务系统可能先给出第 11 节，再给出第 9、10 节。按节次合并后恢复原显示顺序。
    result = []
    for fragments in groups.values():
        fragments.sort(key=lambda item: int(item[1].course_unit[0]))
        first_index, current = fragments[0]
        for index, following in fragments[1:]:
            end = int(current.course_unit[-1])
            if end not in (4, 8) and int(following.course_unit[0]) == end + 1:
                current.course_unit.extend(following.course_unit)
                first_index = min(first_index, index)
            else:
                result.append((first_index, current))
                first_index, current = index, following
        result.append((first_index, current))
    return [lesson for _, lesson in sorted(result)]


class Lesson:
    def __init__(self, list_teacher, courseInfo, courseTime):
        """
        Initialization 在初始化同时解析课程的具体信息
        :param list_teacher: 教师信息JSON格式列表
        :param courseInfo: 课程信息列表
        :param courseTime: 课程时间
        """
        # self.list_teacher = list_teacher  # 节约一点内存...
        # self.courseInfo = courseInfo
        # self.courseTime = courseTime

        """下面开始解析具体信息  Parsing From here"""
        self.teacherName = [list_teacher[i]['name'] for i in range(len(list_teacher))]
        self.courseId = courseInfo[1].replace('"', '')
        # 去除sup标签及自带的`"`
        self.courseName = re.sub(r'<sup .*?>', '', courseInfo[2]).replace('</sup>', '').replace('"', '')
        self.roomId = courseInfo[3].replace('"', '')
        self.roomName = courseInfo[4].replace('"', '')
        temp_weeks = courseInfo[5].replace('"', '')
        self.vaildWeeks = [Week_i for Week_i in range(1, len(temp_weeks)) if temp_weeks[Week_i] == '1']  # So cool!
        self.day_of_week = str(int(courseTime[0][0]) + 1)
        self.course_unit = [str(int(courseTime[i][1]) + 1) for i in range(len(courseTime))]

    @property
    def str_for_print(self):
        str_teacherName = ','.join(self.teacherName)
        str_vaildWeeks = format_weeks(self.vaildWeeks)
        str_courseUnit = ','.join(self.course_unit)
        str_courseTime = "星期" + {
            '1': '一',
            '2': '二',
            '3': '三',
            '4': '四',
            '5': '五',
            '6': '六',
            '7': '日',
        }.get(self.day_of_week) + " 第" + str_courseUnit + "节"
        return '\n'.join(
            [self.courseName, str_teacherName, self.roomName, '第' + str_vaildWeeks + '周', str_courseTime])

    def __str__(self):
        """
        魔法方法输出课程信息
        :return: {str} 课程信息
        """
        return self.str_for_print

    def output_description(self, week):
        """
        输出ics描述
        :param week: {int} 当前周
        :return:description: {str} 合成好的描述字符串
        """
        description = ','.join(self.teacherName) + \
                      " \n当前周次：%d" % week + \
                      " \n上课周次：" + format_weeks(self.vaildWeeks) + \
                      " \n\nPowered by NUAA_ClassSchedule. \nURL: https://github.com/miaotony/NUAA_ClassSchedule "
        return description
