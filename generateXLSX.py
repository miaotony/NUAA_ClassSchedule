#!/usr/bin/env python3
# -*- coding:utf-8 -*-
"""
generateXLSX  生成及导出.xlsx表格文件

@Author: ZegWe
"""
from openpyxl import Workbook
from openpyxl.styles import Alignment, PatternFill, Font
import os
from itertools import groupby
from lessonObj import merge_lessons


def create_xls(lessons, semester_year, semester, stuID):
    """
    生成`.xlsx`表格文件
    :param lessons: {list} 课程列表
    :param semester_year: {str} 学年
    :param semester: {str} 学期
    :param stuID: {str} 学号
    :return: book {class Workbook} 表格
    """
    book = Workbook()
    sheet = book.create_sheet('classTable', 0)
    alignment = Alignment(
        horizontal='center',
        vertical='center',
        shrink_to_fit=True,
        wrap_text=True,
    )
    sheet.merge_cells('A1:H1')
    # print('1\n')
    sheet.cell(1, 1, 'Semester year: ' + semester_year +
               '  Semester: ' + semester + '  ID: ' + stuID).alignment = alignment
    sheet.column_dimensions['A'].width = 3
    sheet.row_dimensions[1].height = 20
    sheet.row_dimensions[2].height = 20

    for i in range(1, 12):
        sheet.cell(i + 2, 1, i).alignment = alignment
        sheet.row_dimensions[i + 2].height = 60
    weekday = ['一', '二', '三', '四', '五', '六', '天']
    ab = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I']

    for i in range(0, 7):
        sheet.cell(2, i + 2, '星期' + weekday[i]).alignment = alignment
        sheet.column_dimensions[ab[i + 1]].width = 20
    # 不同周次的课程可能只重叠一部分节次。先排出每节课，再合并内容相同的格子。
    grid = [[[] for _ in range(11)] for _ in range(7)]
    for lesson in merge_lessons(lessons):
        for unit in lesson.course_unit:
            grid[int(lesson.day_of_week) - 1][int(unit) - 1].append(lesson.str_for_print)
    for column, day in enumerate(grid, 2):
        row = 3
        for courses, cells in groupby(day):
            height = len(list(cells))
            if courses:
                if height > 1:
                    sheet.merge_cells(start_row=row, start_column=column,
                                      end_row=row + height - 1, end_column=column)
                cell = sheet.cell(row, column)
                cell.value = '\n\n'.join(courses)
                cell.alignment = alignment
                cell.fill = PatternFill('solid', 'FFFF00')
            row += height
    return book


def export_xls(xls, semester_year, semester, stuID):
    """
    导出表格文件
    :param xls: {class Workbook} 表格
    :param semester_year: {str} 学年
    :param semester: {str} 学期
    :param stuID: {str} 学号
    :return: None
    """
    try:
        filename = 'NUAAiCal-Data/Schedule_' + stuID + \
            '_' + semester_year + '-' + semester + '.xlsx'
        xls.save(os.path.abspath(filename))
        print('表格文件已导出到 \"' + os.path.abspath(filename) + '\"。')
    except Exception as e:
        print('ERROR! 导出到xlsx文件错误')
        print(e)
