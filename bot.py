import discord
from discord import app_commands, ui
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
from dotenv import load_dotenv
import io
import os

load_dotenv()

# ══════════════════════════════════════════
#  설정 (여기만 수정하면 됨)
# ══════════════════════════════════════════
BOT_TOKEN  = os.getenv("BOT_TOKEN")
BASE_IMAGE = "base.png"
FONT_PATH  = "KBIZ한마음명조 B.ttf"

# ── 폰트 크기 ──────────────────────────────
PREFIX_FONT_SZ   = 60    # 머릿말
MAIN_FONT_SZ     = 180   # 제목 기본 크기 (10글자 이하)
MAIN_FONT_SZ_MIN = 90    # 제목 최소 크기 (아무리 길어도 이 이하로는 안 줄어듦)
SUB_FONT_SZ      = 70    # 부제

# ── 글로우 설정 ────────────────────────────
TEXT_COLOR  = (230, 240, 255, 255)
GLOW_COLOR  = (180, 210, 255, 160)
GLOW_BLUR   = 8
GLOW_PASSES = 4

# ── 레이아웃 ───────────────────────────────
TEXT_X          = 820
TEXT_MAX_WIDTH  = 1850  # 이 너비 넘으면 2줄로 자동 분리
BANNER_TOP      = 80
BANNER_BOTTOM   = 660
GAP_PREFIX_MAIN = 15
GAP_MAIN_SUB    = 25
LINE_GAP        = 10
# ══════════════════════════════════════════


def auto_main_font(text: str) -> ImageFont.FreeTypeFont:
    """10글자 초과 시 글자 수 비례로 폰트 크기 축소"""
    if len(text) <= 10:
        return ImageFont.truetype(FONT_PATH, MAIN_FONT_SZ)
    size = max(int(MAIN_FONT_SZ * 10 / len(text)), MAIN_FONT_SZ_MIN)
    return ImageFont.truetype(FONT_PATH, size)


def wrap_text(text: str, font, draw) -> list[str]:
    """최대 너비 초과 시 최대 2줄로 자동 분리"""
    if draw.textbbox((0, 0), text, font=font)[2] <= TEXT_MAX_WIDTH:
        return [text]

    words = text.split(' ')
    if len(words) == 1:
        mid = len(text) // 2
        return [text[:mid], text[mid:]]

    best = 1
    for i in range(1, len(words)):
        l1 = ' '.join(words[:i])
        l2 = ' '.join(words[i:])
        w1 = draw.textbbox((0, 0), l1, font=font)[2]
        w2 = draw.textbbox((0, 0), l2, font=font)[2]
        if w1 <= TEXT_MAX_WIDTH and w2 <= TEXT_MAX_WIDTH:
            best = i
            break
    return [' '.join(words[:best]), ' '.join(words[best:])]


def draw_glow(img: Image.Image, text: str, font, x: int, y: int) -> Image.Image:
    """텍스트에 글로우 효과 적용 — 배너 알파 영역 안에서만 빛남"""
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).text((x, y), text, font=font, fill=GLOW_COLOR)
    for _ in range(GLOW_PASSES):
        glow = glow.filter(ImageFilter.GaussianBlur(radius=GLOW_BLUR))

    base_alpha = img.getchannel('A')
    r, g, b, a = glow.split()
    glow = Image.merge("RGBA", (r, g, b, ImageChops.multiply(a, base_alpha)))

    tl = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(tl).text((x, y), text, font=font, fill=TEXT_COLOR)
    return Image.alpha_composite(Image.alpha_composite(img, glow), tl)


def create_directive_image(prefix: str, main_text: str, sub_text: str) -> io.BytesIO:
    base = Image.open(BASE_IMAGE).convert("RGBA")
    pf = ImageFont.truetype(FONT_PATH, PREFIX_FONT_SZ)
    mf = auto_main_font(main_text)   # ← 글자 수 따라 자동 크기 조절
    sf = ImageFont.truetype(FONT_PATH, SUB_FONT_SZ)

    tmp = ImageDraw.Draw(base.copy())

    main_lines = wrap_text(main_text, mf, tmp)
    line_h     = tmp.textbbox((0, 0), main_lines[0], font=mf)[3]
    main_total = line_h * len(main_lines) + LINE_GAP * (len(main_lines) - 1)

    sh = tmp.textbbox((0, 0), sub_text, font=sf)[3]

    if prefix:
        ph       = tmp.textbbox((0, 0), prefix, font=pf)[3]
        total_h  = ph + GAP_PREFIX_MAIN + main_total + GAP_MAIN_SUB + sh
        prefix_y = BANNER_TOP + (BANNER_BOTTOM - BANNER_TOP - total_h) // 2
        main_y   = prefix_y + ph + GAP_PREFIX_MAIN
    else:
        total_h = main_total + GAP_MAIN_SUB + sh
        main_y  = BANNER_TOP + (BANNER_BOTTOM - BANNER_TOP - total_h) // 2

    sub_y = main_y + main_total + GAP_MAIN_SUB

    result = base
    if prefix:
        result = draw_glow(result, prefix, pf, TEXT_X, prefix_y)
    for i, line in enumerate(main_lines):
        y = main_y + i * (line_h + LINE_GAP)
        result = draw_glow(result, line, mf, TEXT_X, y)
    result = draw_glow(result, sub_text, sf, TEXT_X, sub_y)

    buf = io.BytesIO()
    result.save(buf, format="PNG")
    buf.seek(0)
    return buf


# ══════════════════════════════════════════
#  모달
# ══════════════════════════════════════════
class DirectiveModal(ui.Modal, title="지령 발령"):
    머릿말 = ui.TextInput(
        label="머릿말 (선택)",
        placeholder="예) Limbus Company Enkephalin",
        required=False,
        max_length=30,
    )
    제목 = ui.TextInput(
        label="제목",
        placeholder="예) LCE에 입사하라.",
        required=True,
        max_length=50,
    )
    부제 = ui.TextInput(
        label="부제 (선택)",
        placeholder="기본값: Call New Index",
        required=False,
        max_length=27,
        default="Call New Index",
    )

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer()
        try:
            buf = create_directive_image(
                str(self.머릿말),
                str(self.제목),
                str(self.부제) or "Call New Index",
            )
            file = discord.File(buf, filename="The Index.png")
            await interaction.followup.send(file=file)
        except FileNotFoundError as e:
            await interaction.followup.send(
                f"⚠️ 파일 없음: `{e.filename}`\n"
                "`base.png` 와 폰트 파일이 봇 폴더에 있는지 확인해주세요."
            )
        except Exception as e:
            await interaction.followup.send(f"⚠️ 오류: {e}")


# ══════════════════════════════════════════
#  슬래시 커맨드 & 봇 실행
# ══════════════════════════════════════════
intents = discord.Intents.default()
client  = discord.Client(intents=intents)
tree    = app_commands.CommandTree(client)


@tree.command(name="지령", description="지령을 발령합니다")
async def directive(interaction: discord.Interaction):
    await interaction.response.send_modal(DirectiveModal())


@client.event
async def on_ready():
    await tree.sync()
    print(f"✅ {client.user} 준비 완료.")


client.run(BOT_TOKEN)