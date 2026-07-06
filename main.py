import re
from datetime import datetime, timedelta

# ================= 配置部分 =================
START_DATE_STR = input("输入第一周周一的日期（例如2024-09-02）：")  # 第一周周一的日期

TIME_TABLE = {
    1:  ("08:00", "08:45"),
    2:  ("08:55", "09:40"),
    3:  ("10:00", "10:45"),
    4:  ("10:55", "11:40"),
    5:  ("12:00", "12:45"),
    6:  ("12:55", "13:40"),
    7:  ("14:00", "14:45"),
    8:  ("14:55", "15:40"),
    9:  ("16:00", "16:45"),
    10: ("16:55", "17:40"),
    11: ("18:00", "18:45"),
    12: ("18:55", "19:40"),
    13: ("19:50", "20:20"), 
    14: ("20:30", "21:15"),
}

WEEKDAY_MAP = {"星期一": 0, "星期二": 1, "星期三": 2, "星期四": 3, "星期五": 4, "星期六": 5, "星期日": 6}

# ================= 核心逻辑 =================

def parse_week_ranges(week_str):
    """
    解析周数字符串，将其转化为重复规则的分组。
    返回列表: [(起始周, 间隔, 次数), ...]
    例如: "1-15周(单)" -> [(1, 2, 8)]
    例如: "5周,9周,13-15周(单)" -> [(5, 1, 1), (9, 1, 1), (13, 2, 2)]
    """
    groups = []
    clean_str = week_str.replace("周", "")
    parts = clean_str.split(',')
    
    for part in parts:
        interval = 1
        if "(单)" in part:
            interval = 2
            part = part.replace("(单)", "")
        elif "(双)" in part:
            interval = 2
            part = part.replace("(双)", "")
            
        if '-' in part:
            start_w, end_w = map(int, part.split('-'))
            # 计算次数: (末尾 - 起始) // 间隔 + 1
            count = (end_w - start_w) // interval + 1
            groups.append((start_w, interval, count))
        else:
            groups.append((int(part), 1, 1))
    return groups

def create_event(name, location, teacher, weekday, week_info, slot_range, start_monday):
    """
    根据重复规则信息生成一个 VEVENT 块
    week_info: (start_week, interval, count)
    """
    start_w, interval, count = week_info
    slots = [int(s) for s in slot_range.split('-')]
    start_t_str = TIME_TABLE[slots[0]][0]
    end_t_str = TIME_TABLE[slots[-1]][1]
    
    # 计算该周期第一次发生的具体日期
    first_date = start_monday + timedelta(weeks=start_w-1, days=weekday)
    dtstart = first_date.strftime("%Y%m%dT") + start_t_str.replace(":", "") + "00"
    dtend = first_date.strftime("%Y%m%dT") + end_t_str.replace(":", "") + "00"
    
    # 构建 RRULE
    # FREQ=WEEKLY: 每周重复; INTERVAL: 间隔(1或2); COUNT: 总次数
    rrule = f"RRULE:FREQ=WEEKLY;INTERVAL={interval};COUNT={count}"
    
    uid = f"{name}-{start_w}-{weekday}-{slots[0]}@course-calendar"
    
    event = [
        "BEGIN:VEVENT",
        f"SUMMARY:{name}",
        f"LOCATION:{location}",
        f"DESCRIPTION:教师: {teacher}; 课节: {slot_range}",
        f"DTSTART;TZID=Asia/Shanghai:{dtstart}",
        f"DTEND;TZID=Asia/Shanghai:{dtend}",
        rrule,
        f"DTSTAMP:{datetime.now().strftime('%Y%m%dT%H%M%SZ')}",
        f"UID:{uid}",
        "END:VEVENT"
    ]
    return "\n".join(event)

def create_week_indicator_events(start_monday, week_count):
    """
    生成周数指示器全天事件。
    每个事件从对应周周一开始，到下一周周一结束，覆盖连续 7 天。
    """
    events = []
    for week_num in range(1, week_count + 1):
        week_start = start_monday + timedelta(weeks=week_num - 1)
        week_end = week_start + timedelta(days=7)
        uid = f"week-{week_num}@course-calendar"

        event = [
            "BEGIN:VEVENT",
            f"SUMMARY:第 {week_num} 周",
            f"DTSTART;VALUE=DATE:{week_start.strftime('%Y%m%d')}",
            f"DTEND;VALUE=DATE:{week_end.strftime('%Y%m%d')}",
            f"DTSTAMP:{datetime.now().strftime('%Y%m%dT%H%M%SZ')}",
            f"UID:{uid}",
            "END:VEVENT"
        ]
        events.append("\n".join(event))
    return events

def generate_ics(raw_text, start_monday_str):
    start_monday = datetime.strptime(start_monday_str, "%Y-%m-%d")
    lines = [l.strip() for l in raw_text.strip().split('\n') if l.strip()]
    
    all_events = []
    current_day = 0
    i = 0
    
    while i < len(lines):
        line = lines[i]
        if line in WEEKDAY_MAP:
            current_day = WEEKDAY_MAP[line]
            i += 1
            continue
            
        if re.match(r'^\d+-\d+$', line):
            slot_range = line
            course_info = lines[i+1]
            i += 2
            
            # 正则解析
            name_match = re.search(r'^(.*?)[\s◇●○★▲☆]', course_info)
            weeks_match = re.search(r'周数：(.*?)\s', course_info)
            loc_match = re.search(r'上课地点：(.*?)\s', course_info)
            teacher_match = re.search(r'教师\s*：(.*?)\s', course_info)
            
            if not name_match or not weeks_match: continue
                
            name = name_match.group(1).strip()
            week_groups = parse_week_ranges(weeks_match.group(1).strip())
            location = loc_match.group(1).strip() if loc_match else "不排教室"
            teacher = teacher_match.group(1).strip() if teacher_match else "未知"
            
            # 为每一组连续/重复的周生成一个事件
            for wg in week_groups:
                event_str = create_event(name, location, teacher, current_day, wg, slot_range, start_monday)
                all_events.append(event_str)
        else:
            i += 1

    header = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//MyCalendar//ClassSchedule//CN",
        "X-WR-TIMEZONE:Asia/Shanghai",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH"
    ]
    return "\n".join(header + all_events + ["END:VCALENDAR"])

def ask_yes_no(prompt):
    answer = input(prompt).strip().lower()
    return answer in ("y", "yes", "是", "添加")

# ================= 执行 =================
raw_input_data = """
星期	节次	课表信息
星期一
1-2	
物理学引论（荣誉）II◇ 周数：1-16周 校区:闵行 上课地点：东中院3-104  教师 ：王世勇 教学班：(2026-2027-1)-PHY1202H-02
3-4	
概率论◇ 周数：1-16周 校区:闵行 上课地点：东中院4-401  教师 ：张驰豪 教学班：(2026-2027-1)-MATH2701-03
星期二
1-3	
近世代数◇ 周数：1-16周 校区:闵行 上课地点：东中院4-302  教师 ：刘胜利 教学班：(2026-2027-1)-MATH2203-01
7-8	
学子讲坛（3）◇ 周数：1-16周 校区:闵行 上课地点：光彪楼207  教师 ：俞勇 教学班：(2026-2027-1)-CS2985-01
11-13	
习近平新时代中国特色社会主义思想概论◇ 周数：1-16周 校区:闵行 上课地点：东上院102  教师 ：张玲 教学班：(2026-2027-1)-MARX1219-10
星期三
1-2	
概率论◇ 周数：1-16周 校区:闵行 上课地点：东中院4-401  教师 ：张驰豪 教学班：(2026-2027-1)-MATH2701-03
3-4	
物理学引论（荣誉）II◇ 周数：1-16周 校区:闵行 上课地点：东中院3-104  教师 ：王世勇 教学班：(2026-2027-1)-PHY1202H-02
9-10	
形势与政策◇ 周数：4周,8周,12周,15周 校区:闵行 上课地点：东中院2-306  教师 ：赵家鑫 教学班：(2026-2027-1)-MARX1205-37
星期四
3-4	
棒球◇ 周数：1-16周 校区:闵行 上课地点：未排地点  教师 ：杨光 教学班：(2026-2027-1)-PE003C09-03
星期五
1-2	
物理学引论（荣誉）II◇ 周数：1-16周 校区:闵行 上课地点：东中院3-104  教师 ：王世勇 教学班：(2026-2027-1)-PHY1202H-02
6-9	
物理学实验（2）● 周数：2-16周 校区:闵行 上课地点：不排教室  教师 ：叶曦 教学班：(2026-2027-1)-PHY1226-02
11-13	
生命科学发展史◇ 周数：5-15周 校区:闵行 上课地点：东中院4-102  教师 ：孟和 教学班：(2026-2027-1)-BIO1002-01
星期六
1-4	
计算机体系结构◇ 周数：1-16周 校区:闵行 上课地点：不排教室  教师 ：翁健 教学班：(2026-2027-1)-CS2967-01
9-10	
编译器课程设计☆ 周数：1-16周 校区:闵行 上课地点：不排教室  教师 ：俞勇 教学班：(2026-2027-1)-CS2966-01
"""
# raw_input_data = """
# 星期一
# 1-2	
# 数据结构◇ 周数：1-12周 校区:闵行 上课地点：东中院4-202  教师 ：翁惠玉 周学时：2
# 3-4	
# 数学分析（荣誉）II◇ 周数：1-16周 校区:闵行 上课地点：东中院4-201  教师 ：王海涛 周学时：6
# 7-8	
# 物理学引论（荣誉）I◇ 周数：1-16周 校区:闵行 上课地点：东中院4-201  教师 ：孟月 周学时：5
# 9-10	
# 数理逻辑◇ 周数：1-16周 校区:闵行 上课地点：东中院4-201  教师 ：尹强 周学时：3
# 11-12	
# 数据结构◇ 周数：1-16周 校区:闵行 上课地点：不排教室  教师 ：翁惠玉 周学时：2
# 星期二
# 3-4	
# 高阶通用学术英语◇ 周数：1-16周 校区:闵行 上课地点：东下院213  教师 ：黄爱军 周学时：2
# 9-10	
# 学子讲坛（2）◇ 周数：1-16周 校区:闵行 上课地点：光彪楼207  教师 ：俞勇 周学时：2
# 11-13	
# 中国近现代文学名篇赏析◇ 周数：1-11周 校区:闵行 上课地点：东中院1-202  教师 ：韩蕾 周学时：3
# 星期三
# 1-2	
# 数学分析（荣誉）II◇ 周数：1-16周 校区:闵行 上课地点：东中院4-201  教师 ：王海涛 周学时：6
# 3-4	
# 物理学引论（荣誉）I◇ 周数：1-16周 校区:闵行 上课地点：东中院4-201  教师 ：孟月 周学时：5
# 9-10	
# 形势与政策◇ 周数：5周,9周,13-15周(单) 校区:闵行 上课地点：东下院405  教师 ：卢丹阳 周学时：2
# 11-12	
# 数理逻辑◇ 周数：1-15周(单) 校区:闵行 上课地点：东中院4-201  教师 ：尹强 周学时：3
# 11-14	
# 物理学实验（1）● 周数：2-16周(双) 校区:闵行 上课地点：不排教室  教师 ：叶曦 周学时：4
# 星期四
# 1-2	
# 物理学引论（荣誉）I◇ 周数：1-16周 校区:闵行 上课地点：东中院4-201  教师 ：孟月 周学时：5
# 3-4	
# 数据结构◇ 周数：1-12周 校区:闵行 上课地点：东中院4-202  教师 ：翁惠玉 周学时：2
# 7-8	
# 匹克球◇ 周数：1-16周 校区:闵行 上课地点：紫荆街网球场  教师 ：单西瑶 周学时：2
# 星期五
# 3-4	
# 数学分析（荣誉）II◇ 周数：1-16周 校区:闵行 上课地点：东中院4-201  教师 ：王海涛 周学时：6
# 6-8	
# 中国近现代史纲要◇ 周数：1-16周 校区:闵行 上课地点：中院213  教师 ：彭正德 周学时：3
# 9-10	
# 军事理论◇ 周数：1-16周 校区:闵行 上课地点：上院103  教师 ：张晋豪 周学时：2
# """

ics_content = generate_ics(raw_input_data, START_DATE_STR)

if ask_yes_no("是否添加周数指示器？(y/N)："):
    week_count = int(input("需要生成多少周的周数指示器？：").strip())
    start_monday = datetime.strptime(START_DATE_STR, "%Y-%m-%d")
    week_events = create_week_indicator_events(start_monday, week_count)
    ics_content = ics_content.replace("END:VCALENDAR", "\n".join(week_events + ["END:VCALENDAR"]))

with open("curriculum.ics", "w", encoding="utf-8") as f:
    f.write(ics_content)

print("生成成功！使用了重复周期(RRULE)优化。文件: curriculum.ics")
