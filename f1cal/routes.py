from PIL import ImageDraw
from bottle import route, default_app
from datetime import datetime as dt, timezone as tz
from typing import Final
from calendar import day_abbr as day_abbrs
from calendar import day_name as day_names

from .data_sources import schedule
from .font import F1Reg, F1Bold, F1Wide
from .pillow_helpers import serve_image_inky, EPaperDisplay, InkyCol, break_lines, fit_font

# import debug routes
# from .debug_routes import app as debug_app
# default_app().mount("/", debug_app)

@route('/debug/schedule')
def debug_schedule():
    # TODO: move this out and put it in some nice web page.
    return repr(schedule.get_next_grand_prix())

@route('/')
def index():
    return "Hello, world!"


@route('/inky/hello')
@serve_image_inky
def hello_inky(draw: ImageDraw, epd: EPaperDisplay):
    """
        "Test pattern" colour bars
    """
    num_cols: Final[int] = len(InkyCol)
    print(f"{num_cols=}")
    col_width: Final[float] = epd.WIDTH / num_cols

    for i, colour in enumerate(InkyCol):
        start_xy = (i * col_width, 0)
        end_xy = ((i + 1) * col_width, epd.HEIGHT)
        print(i, colour, start_xy, end_xy)
        draw.rectangle([start_xy, end_xy], fill=colour.value, width=0)


@route('/inky/text')
@serve_image_inky
def text_inky(draw: ImageDraw, epd: EPaperDisplay):
    draw.rectangle([0, 0, epd.WIDTH, epd.HEIGHT], fill=InkyCol.RED.value)

    draw.text([5, 5], text="2022 British Grand Prix", font=F1Wide(21), fill=InkyCol.BLACK.value)

    margin = epd.WIDTH * 0.05

    active_width = int(epd.WIDTH - margin * 2)

    script1 = "\"Leclerc has that inside line. Perez goes off the track, cuts the chicane. Off goes Leclerc...\""
    script2 = "Through goes Hamilton, unbelievable stuff!"

    script1_y = margin

    font = F1Reg(36)
    lines = list(break_lines(script1, draw, font, active_width))
    draw.multiline_text([epd.WIDTH / 2, script1_y], anchor="ma", text='\n'.join(lines), fill=InkyCol.BLACK.value,
                        font=font)
    bbox1 = draw.multiline_textbbox([epd.WIDTH / 2, script1_y], anchor="ma", text='\n'.join(lines), font=font)

    script2 = script2.upper()
    font = F1Bold(56)
    lines = list(break_lines(script2, draw, font, active_width))
    draw.multiline_text([
        bbox1[0],
        bbox1[3] + margin / 2
    ],
        anchor="la",
        text='\n'.join(lines), fill=InkyCol.WHITE.value, font=font)

    script3 = "123456790"
    pt = epd.WIDTH / len(script3)

    while True:
        lines = list(break_lines(script3, draw, F1Bold(pt), epd.WIDTH))
        if len(lines) > 1:
            pt -= 2
        else:
            break
    draw.multiline_text([epd.WIDTH, epd.HEIGHT], anchor="rd", text=script3, fill=InkyCol.ORANGE.value, font=F1Bold(pt))


@route('/inky/countdown')
@serve_image_inky
def countdown_inky(draw: ImageDraw, epd: EPaperDisplay):
    next_gp = schedule.get_next_grand_prix()
    days: int = (next_gp.DTSTART - dt.now(tz.utc)).days

    if days < 7:
        return raceweek_inky(draw, epd)

    draw.rectangle([0, 0, epd.WIDTH, epd.WIDTH], fill=InkyCol.BLACK.value)

    font = F1Bold(300)

    # Draw number in center of screen
    draw.text(
        [
            epd.WIDTH / 2,
            epd.HEIGHT / 2
        ],
        anchor="mm",
        text=str(days),
        font=font,
        fill=InkyCol.WHITE.value
    )

    bb = draw.textbbox(
        [
            epd.WIDTH / 2,
            epd.HEIGHT / 2
        ],
        anchor="mm",
        text=str(days), font=font)

    caption = "days to go"
    draw.text(
        [
            epd.WIDTH / 2,
            bb[3] + 8
        ],
        anchor="ma",
        text=caption,
        font=F1Reg(52),
        fill=InkyCol.RED.value
    )

    draw.text([0, 0], anchor="la", text=f"{next_gp.DTSTART.year} Formula 1 World Championship", font=F1Wide(18), fill=InkyCol.WHITE.value)

@route("/inky/timetable")
@serve_image_inky
def session_timetable(draw: ImageDraw, epd: EPaperDisplay):
    sessions_by_day : dict[int, list] = {}
    for ev in schedule.get_sessions_for_round():
        key = ev.DTSTART.day
        if key not in sessions_by_day:
            sessions_by_day[key] = []
        sessions_by_day[key].append(ev)

    any_session = next(iter(sessions_by_day.values()))[0]
    text = f"{any_session.DTSTART.year} {schedule.split_session_summary(any_session).round}"
    title_pt = fit_font(text, draw, F1Wide, epd.WIDTH - 32)
    draw.rectangle([0,0, epd.WIDTH, title_pt + 32], fill=InkyCol.BLACK.value)

    draw.text([16,16], text, anchor="lt", font=F1Wide(title_pt), fill=InkyCol.WHITE.value)

    font_size = 36
    font_normal = F1Reg(font_size)
    font_bold = F1Bold(font_size)

    y = title_pt + 48

    for day_num in sessions_by_day.keys():
        draw.text([16, y], day_names[day_num], font=F1Wide(font_size), fill=InkyCol.BLACK.value)

        for ev in sessions_by_day[day_num]:
            text = schedule.split_session_summary(ev).session

            font = font_normal
            fill = InkyCol.BLACK.value
            if any(c in ev.categories for c in ["Qualifying", "Sprint", "Sprint Qualifying"]):
                font = font_bold
            if "Grand Prix" in ev.categories:
                font = font_bold
                fill = InkyCol.RED.value

            draw.text([epd.WIDTH * 0.5, y], text, anchor="la", font=font, fill=fill)

            # TODO: convert times to local tz (set from config or get from environment)
            text = f"{ev.DTSTART.hour:2}:{ev.DTSTART.minute:02}"

            draw.text([epd.WIDTH - 16, y], text, anchor="ra", font=font, fill=fill)

            y += font_size * 1.1

        y += font_size * 0.4

    draw.text([epd.WIDTH - 8, epd.HEIGHT - 8], "All times UTC", anchor="rb", font=F1Reg(16), fill=InkyCol.BLACK.value)


# Not annotated because it's delegated to from countdown_inky
def raceweek_inky(draw : ImageDraw, epd: EPaperDisplay):
    draw.rectangle([0,0, epd.WIDTH, epd.HEIGHT], fill=InkyCol.RED.value)

    font = F1Bold(180)

    margin = 16

    textAnchor = [epd.WIDTH / 2, 20]

    draw.text(
        textAnchor,
        anchor="rt",
        text="RA",
        font=font,
        fill=InkyCol.WHITE.value
    )

    draw.text(textAnchor, anchor="lt",text="WE", font=font, fill=InkyCol.BLACK.value)

    bb = draw.textbbox(textAnchor, anchor="rt", text="RA", font=font)

    textAnchor[1] = bb[3] + margin

    draw.text(
        textAnchor,
        anchor="rt",
        text="CE",
        font=font,
        fill=InkyCol.WHITE.value
    )

    draw.text(textAnchor, anchor="lt", text="EK", font=font, fill=InkyCol.BLACK.value)

    bb = draw.textbbox(textAnchor,
        anchor="rt",
        text="CE",
        font=font)
    
    next_gp_round = schedule.split_session_summary(schedule.get_next_grand_prix()).round
    font = F1Reg(28)

    draw.text([epd.WIDTH / 2, epd.HEIGHT - 8], anchor="mb", text=next_gp_round, font=font, fill=InkyCol.BLACK.value)

    # next_gp.
