import asyncio
import io
import json
import logging
import os
import random
from collections import defaultdict
from pathlib import Path

import discord
from discord import app_commands
from discord.ext import commands
from PIL import Image, ImageDraw, ImageFont

PINK = discord.Colour(0xF4A6C8)
EMERALD = discord.Colour(0x0F8A5F)

CONFIG_PATH = Path(__file__).with_name("config.json")
STUDENT_ROLE = "Shiz Student"
STAFF_ROLE = "Wizard's Guard"
NAMES = {
    "welcome": "🫧・welcome-to-oz",
    "verify": "🪄・shiz-enrollment",
    "ticket_panel": "💚・ask-the-wizard",
    "logs": "📜・grimmerie-logs",
    "tickets": "Emerald City Tickets",
}


def load_config() -> dict:
    if CONFIG_PATH.exists():
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return {}


config: dict = load_config()
ticket_locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)


def save_config() -> None:
    tmp = CONFIG_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(config, indent=2), encoding="utf-8")
    tmp.replace(CONFIG_PATH)


def guild_cfg(guild: discord.Guild) -> dict:
    return config.get(str(guild.id), {})


def embed(title: str, text: str, colour: discord.Colour = PINK) -> discord.Embed:
    ribbon = "୨୧ ┈┈┈┈┈┈┈┈┈┈┈┈ ୨୧"
    e = discord.Embed(title=title, description=f"{ribbon}\n{text}\n{ribbon}", colour=colour)
    e.set_footer(text="🎀 pink goes good with green 💚 ˚₊‧꒰ა ♡ ໒꒱‧₊˚")
    return e


async def reply(interaction: discord.Interaction, text: str) -> None:
    if interaction.response.is_done():
        await interaction.followup.send(text, ephemeral=True)
    else:
        await interaction.response.send_message(text, ephemeral=True)


async def log(guild: discord.Guild, e: discord.Embed, file: discord.File | None = None) -> bool:
    channel = guild.get_channel(guild_cfg(guild).get("logs", 0))
    if not isinstance(channel, discord.TextChannel):
        return False
    try:
        if file:
            await channel.send(embed=e, file=file)
        else:
            await channel.send(embed=e)
        return True
    except discord.HTTPException:
        logging.exception("Could not write to the log channel")
        return False


# ---------------------------------------------------------------- art

def draw_heart(art: ImageDraw.ImageDraw, x: float, y: float, r: float, fill: tuple) -> None:
    art.ellipse([x - r, y - r * 0.8, x, y + r * 0.2], fill=fill)
    art.ellipse([x, y - r * 0.8, x + r, y + r * 0.2], fill=fill)
    art.polygon([(x - r * 0.96, y - r * 0.1), (x + r * 0.96, y - r * 0.1), (x, y + r)], fill=fill)


def draw_bow(art: ImageDraw.ImageDraw, x: float, y: float, s: float, fill: tuple, edge: tuple) -> None:
    for side in (-1, 1):
        art.polygon([(x, y), (x + side * s * .5, y + s * 1.1), (x + side * s * .9, y + s * .8)],
                    fill=fill, outline=edge, width=4)
        art.polygon([(x, y), (x + side * s * 1.3, y - s * .7), (x + side * s * 1.5, y),
                     (x + side * s * 1.3, y + s * .5)], fill=fill, outline=edge, width=4)
    art.ellipse([x - s * .3, y - s * .3, x + s * .3, y + s * .3], fill=fill, outline=edge, width=4)


def draw_banner(title: str, subtitle: str) -> io.BytesIO:
    """Pastel banner with lace trim, bows, hearts, bubbles and sparkles."""
    w, h = 2400, 720  # drawn at double size, then shrunk for smooth edges
    pink, mint, deep, white = (255, 190, 220), (170, 232, 200), (16, 110, 78), (255, 255, 255)
    img = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)
    for x in range(w):
        t = x / (w - 1)
        draw.line([(x, 0), (x, h)], fill=tuple(round(a + (b - a) * t) for a, b in zip(pink, mint)))
    art = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(title)  # same title, same artwork
    for _ in range(26):
        x, y, r = rng.randrange(w), rng.randrange(h), rng.randrange(25, 90)
        art.ellipse([x - r, y - r, x + r, y + r], fill=(*white, 50), outline=(*white, 200), width=5)
        art.ellipse([x - r // 2, y - r // 2, x - r // 6, y - r // 6], fill=(*white, 220))
    for _ in range(34):
        x, y, r = rng.randrange(w), rng.randrange(h), rng.randrange(14, 34)
        draw_heart(art, x, y, r, rng.choice([(244, 126, 176, 200), (*white, 220), (60, 170, 125, 170)]))
    for _ in range(45):
        x, y, r = rng.randrange(w), rng.randrange(h), rng.randrange(8, 26)
        art.polygon([(x, y - r), (x + r / 4, y - r / 4), (x + r, y), (x + r / 4, y + r / 4),
                     (x, y + r), (x - r / 4, y + r / 4), (x - r, y), (x - r / 4, y - r / 4)], fill=white)
    for x in range(0, w + 1, 80):  # lace trim
        for y in (0, h):
            art.ellipse([x - 48, y - 48, x + 48, y + 48], fill=white)
            art.ellipse([x - 10, y - 10 + (24 if y == 0 else -24), x + 10, y + 10 + (24 if y == 0 else -24)],
                        fill=(244, 150, 190))
    art.rounded_rectangle([250, 165, w - 250, h - 150], radius=190, fill=(255, 250, 244, 238),
                          outline=(244, 126, 176), width=10)
    art.rounded_rectangle([278, 193, w - 278, h - 178], radius=165, outline=(60, 170, 125), width=4)
    draw_bow(art, w / 2, 165, 70, (244, 140, 188), (190, 70, 125))
    for x in (250, w - 250):
        draw_heart(art, x, (h + 15) / 2, 55, (244, 126, 176))
        draw_heart(art, x, (h + 15) / 2, 28, (255, 214, 232))
    for text, y, size, colour in ((title, 345, 140, deep), (subtitle, 475, 64, (196, 70, 128))):
        font = ImageFont.load_default(size)
        while draw.textlength(text, font=font) > w - 720 and size > 40:
            size -= 6
            font = ImageFont.load_default(size)
        if size > 100:  # pink drop shadow on the big title
            art.text((w / 2 + 6, y + 7), text, font=font, fill=(255, 170, 208), anchor="mm")
        art.text((w / 2, y), text, font=font, fill=colour, anchor="mm", stroke_width=1, stroke_fill=colour)
    out = io.BytesIO()
    img.resize((1200, 360), Image.LANCZOS).save(out, "PNG")
    out.seek(0)
    return out


async def banner_file(title: str, subtitle: str) -> discord.File:
    data = await asyncio.to_thread(draw_banner, title, subtitle)
    return discord.File(data, filename="banner.png")


# ---------------------------------------------------------------- verify

class VerifyModal(discord.ui.Modal, title="Shiz University Enrollment"):
    def __init__(self) -> None:
        super().__init__()
        self.code = f"OZ-{random.randint(1000, 9999)}"
        self.answer = discord.ui.TextInput(label=f"Type this spell: {self.code}", max_length=10)
        self.add_item(self.answer)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        if self.answer.value.strip().upper() != self.code:
            await reply(interaction, "🧹 That spell fizzled. Press the button and try again.")
            return
        role = interaction.guild.get_role(guild_cfg(interaction.guild).get("student_role", 0))
        if role is None:
            await reply(interaction, "The student role is missing. Ask an admin to run /setup.")
            return
        try:
            await interaction.user.add_roles(role, reason="Passed verification")
        except discord.Forbidden:
            await reply(interaction, "I can't give that role. Move my role above it in Server Settings.")
            return
        await reply(interaction, "🫧 You're enrolled! Welcome to Shiz.")
        await log(interaction.guild, embed("Student enrolled", interaction.user.mention, EMERALD))


class VerifyView(discord.ui.View):
    def __init__(self) -> None:
        super().__init__(timeout=None)

    @discord.ui.button(label="Enroll at Shiz", emoji="🪄",
                       style=discord.ButtonStyle.success, custom_id="wicked:verify")
    async def verify(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        if interaction.user.get_role(guild_cfg(interaction.guild).get("student_role", 0)):
            await reply(interaction, "You're already enrolled, silly! 🫧")
            return
        await interaction.response.send_modal(VerifyModal())


# ---------------------------------------------------------------- tickets

def is_staff(member: discord.Member) -> bool:
    role_id = guild_cfg(member.guild).get("staff_role", 0)
    return member.guild_permissions.manage_guild or member.get_role(role_id) is not None


def ticket_owner(channel: discord.abc.GuildChannel) -> int | None:
    topic = getattr(channel, "topic", None) or ""
    prefix = "ticket-owner:"
    return int(topic[len(prefix):]) if topic.startswith(prefix) else None


class ConfirmClose(discord.ui.View):
    def __init__(self) -> None:
        super().__init__(timeout=60)

    @discord.ui.button(label="Yes, close it", emoji="🧹", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        self.stop()
        await interaction.response.defer(ephemeral=True, thinking=True)
        channel = interaction.channel
        lines = []
        async for m in channel.history(limit=None, oldest_first=True):
            files = " ".join(a.url for a in m.attachments)
            lines.append(f"[{m.created_at:%Y-%m-%d %H:%M} UTC] {m.author}: {m.clean_content} {files}".rstrip())
        data = io.BytesIO("\n".join(lines).encode("utf-8"))
        saved = await log(
            interaction.guild,
            embed("Ticket closed", f"`{channel.name}` closed by {interaction.user.mention}", EMERALD),
            discord.File(data, filename=f"{channel.name}.txt"),
        )
        if not saved:
            await reply(interaction, "I couldn't save the transcript, so the ticket stays open.")
            return
        await channel.delete(reason=f"Ticket closed by {interaction.user}")


class CloseView(discord.ui.View):
    def __init__(self) -> None:
        super().__init__(timeout=None)

    @discord.ui.button(label="Close ticket", emoji="🧹",
                       style=discord.ButtonStyle.danger, custom_id="wicked:close")
    async def close(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        if interaction.user.id != ticket_owner(interaction.channel) and not is_staff(interaction.user):
            await reply(interaction, "Only the ticket owner or staff can close this.")
            return
        await interaction.response.send_message("Close this ticket?", view=ConfirmClose(), ephemeral=True)


class TicketView(discord.ui.View):
    def __init__(self) -> None:
        super().__init__(timeout=None)

    @discord.ui.button(label="Summon the Wizard", emoji="💚",
                       style=discord.ButtonStyle.success, custom_id="wicked:ticket")
    async def open_ticket(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        await interaction.response.defer(ephemeral=True, thinking=True)
        guild, user = interaction.guild, interaction.user
        cfg = guild_cfg(guild)
        category = guild.get_channel(cfg.get("tickets", 0))
        staff = guild.get_role(cfg.get("staff_role", 0))
        if not isinstance(category, discord.CategoryChannel) or staff is None:
            await reply(interaction, "Tickets aren't set up. Ask an admin to run /setup.")
            return
        async with ticket_locks[user.id]:  # stops double clicks making two tickets
            for ch in category.text_channels:
                if ticket_owner(ch) == user.id:
                    await reply(interaction, f"You already have a ticket: {ch.mention}")
                    return
            talk = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                               read_message_history=True, attach_files=True)
            channel = await category.create_text_channel(
                f"ticket-{user.name}"[:100],
                topic=f"ticket-owner:{user.id}",
                overwrites={
                    guild.default_role: discord.PermissionOverwrite(view_channel=False),
                    user: talk, staff: talk, guild.me: talk,
                },
            )
        await channel.send(
            f"{user.mention} {staff.mention}",
            embed=embed("The Wizard will see you now 💚", "Tell us what you need help with."),
            view=CloseView(),
            allowed_mentions=discord.AllowedMentions(users=True, roles=True),
        )
        await reply(interaction, f"Your ticket is ready: {channel.mention}")


# ---------------------------------------------------------------- all-in-one panel

class SortingButton(discord.ui.Button):
    def __init__(self) -> None:
        super().__init__(label="Pink or Green?", emoji="🫧",
                         style=discord.ButtonStyle.secondary, custom_id="wicked:sorting")

    async def callback(self, interaction: discord.Interaction) -> None:
        pink = random.randint(0, 100)
        name = "Glinda 🫧" if pink >= 50 else "Elphaba 🧹"
        await reply(interaction, f"You're giving {name}: {pink}% pink, {100 - pink}% green.")


# panel key: (environment variable, banner title, banner subtitle, heading, text)
SCRIPTS = {
    "main": ("MAIN_SCRIPT", "MAIN SCRIPT", "from the Grimmerie", "📜 Main Script Panel",
             "Press the button to get the main script."),
    "skin": ("SKIN_SCRIPT", "SKIN CHANGER", "pink or green, your pick", "🎨 Skin Changer Panel",
             "Press the button to get the skin changer."),
}


class ScriptButton(discord.ui.Button):
    def __init__(self, key: str) -> None:
        super().__init__(label="Get script", emoji="✨",
                         style=discord.ButtonStyle.success, custom_id=f"wicked:script:{key}")
        self.key = key

    async def callback(self, interaction: discord.Interaction) -> None:
        cfg = guild_cfg(interaction.guild)
        if not (is_staff(interaction.user) or interaction.user.get_role(cfg.get("student_role", 0))):
            await reply(interaction, "Enroll at Shiz first. If you have, ask an admin to run /design.")
            return
        script = os.getenv(SCRIPTS[self.key][0], "").strip()
        if not script:
            await reply(interaction, "This script hasn't been added yet.")
        elif len(script) <= 1900 and "```" not in script:
            await reply(interaction, f"```lua\n{script}\n```")
        else:
            file = discord.File(io.BytesIO(script.encode("utf-8")), filename=f"{self.key}.lua")
            await interaction.response.send_message(file=file, ephemeral=True)


def script_view(key: str) -> discord.ui.View:
    view = discord.ui.View(timeout=None)
    view.add_item(ScriptButton(key))
    return view


def script_card(key: str) -> tuple:
    _, title, subtitle, heading, text = SCRIPTS[key]
    return title, subtitle, heading, text, PINK if key == "skin" else EMERALD, script_view(key)


def hub_view() -> discord.ui.View:
    """Enroll, ticket and sorting buttons on one message."""
    view = discord.ui.View(timeout=None)
    view.add_item(VerifyView().children[0])
    view.add_item(TicketView().children[0])
    view.add_item(SortingButton())
    return view


# ---------------------------------------------------------------- bot

class WickedBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.members = True
        intents.message_content = True  # needed for transcripts
        super().__init__(command_prefix=commands.when_mentioned, intents=intents,
                         allowed_mentions=discord.AllowedMentions(everyone=False, roles=False))

    async def setup_hook(self) -> None:
        for view in (VerifyView(), TicketView(), CloseView(), hub_view(), script_view("main"), script_view("skin")):
            self.add_view(view)  # buttons keep working after restarts
        await self.tree.sync()

    async def on_ready(self) -> None:
        logging.info("Logged in as %s", self.user)
        await self.change_presence(activity=discord.Activity(
            type=discord.ActivityType.watching, name="over the Emerald City 💚"))

    async def on_member_join(self, member: discord.Member) -> None:
        cfg = guild_cfg(member.guild)
        channel = member.guild.get_channel(cfg.get("welcome", 0))
        if not isinstance(channel, discord.TextChannel):
            return
        verify = f"<#{cfg.get('verify', 0)}>"
        e = embed("🫧 A new student has floated in! 🫧",
                  f"Welcome to **{member.guild.name}**, {member.mention}!\n"
                  f"Head to {verify} to enroll at Shiz.")
        e.set_thumbnail(url=member.display_avatar.url)
        e.add_field(name="Student number", value=str(member.guild.member_count))
        e.set_image(url="attachment://banner.png")
        await channel.send(member.mention, embed=e,
                           file=await banner_file("WELCOME TO OZ", "a new student has floated in"))

    async def on_member_remove(self, member: discord.Member) -> None:
        await log(member.guild, embed("Flew west 🧹", f"**{member}** left the server.", EMERALD))


bot = WickedBot()


async def get_role(guild: discord.Guild, key: str, name: str, colour: discord.Colour) -> discord.Role:
    role = guild.get_role(guild_cfg(guild).get(key, 0)) or discord.utils.get(guild.roles, name=name)
    return role or await guild.create_role(name=name, colour=colour)


async def get_channel(guild: discord.Guild, key: str, overwrites: dict) -> discord.TextChannel:
    channel = (guild.get_channel(guild_cfg(guild).get(key, 0))
               or discord.utils.get(guild.text_channels, name=NAMES[key]))
    return channel or await guild.create_text_channel(NAMES[key], overwrites=overwrites)


async def post_panel(channel: discord.TextChannel, e: discord.Embed, view: discord.ui.View) -> None:
    async for message in channel.history(limit=20):
        if message.author == channel.guild.me and message.components:
            return
    await channel.send(embed=e, view=view)


@bot.tree.command(description="Create the Oz roles, channels and panels")
@app_commands.guild_only()
@app_commands.default_permissions(administrator=True)
async def setup(interaction: discord.Interaction) -> None:
    await interaction.response.defer(ephemeral=True, thinking=True)
    staff = await build_oz(interaction.guild)
    await reply(interaction, f"✨ Oz is ready. Give your helpers the {staff.mention} role.")


async def build_oz(guild: discord.Guild) -> discord.Role:
    student = await get_role(guild, "student_role", STUDENT_ROLE, PINK)
    staff = await get_role(guild, "staff_role", STAFF_ROLE, EMERALD)

    hidden = discord.PermissionOverwrite(view_channel=False)
    read_only = discord.PermissionOverwrite(view_channel=True, send_messages=False,
                                            read_message_history=True)
    me = discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True,
                                     attach_files=True, read_message_history=True)

    welcome = await get_channel(guild, "welcome", {guild.default_role: read_only, guild.me: me})
    verify = await get_channel(guild, "verify", {
        guild.default_role: read_only, student: hidden, guild.me: me})
    panel = await get_channel(guild, "ticket_panel", {
        guild.default_role: hidden, student: read_only, staff: read_only, guild.me: me})
    logs = await get_channel(guild, "logs", {
        guild.default_role: hidden, staff: read_only, guild.me: me})
    category = (guild.get_channel(guild_cfg(guild).get("tickets", 0))
                or discord.utils.get(guild.categories, name=NAMES["tickets"])
                or await guild.create_category(NAMES["tickets"], overwrites={
                    guild.default_role: hidden, staff: read_only, guild.me: me}))

    config[str(guild.id)] = {
        "student_role": student.id, "staff_role": staff.id, "welcome": welcome.id,
        "verify": verify.id, "ticket_panel": panel.id, "logs": logs.id, "tickets": category.id,
    }
    save_config()

    await post_panel(verify, embed("🪄 Shiz University Enrollment",
                                   "Press the button and type the spell to unlock Oz."), VerifyView())
    await post_panel(panel, embed("💚 Ask the Wizard",
                                  "Need help? Open a private ticket below.", EMERALD), TicketView())
    return staff


async def show(channel: discord.TextChannel, title: str, subtitle: str, heading: str, text: str,
               colour: discord.Colour, view: discord.ui.View | None = None) -> None:
    """Post a bannered card, or restyle the one already there."""
    e = embed(heading, text, colour)
    e.set_image(url="attachment://banner.png")
    file = await banner_file(title, subtitle)
    extra = {"view": view} if view else {}
    async for message in channel.history(limit=50):
        if message.author == channel.guild.me and message.embeds and message.embeds[0].title == heading:
            await message.edit(embed=e, attachments=[file], **extra)
            return
    await channel.send(embed=e, file=file, **extra)


# (channel name, access, card text, previous name)
# access: news = staff post, chat = members post
LAYOUT = [
    ("status", "˚₊‧ 🟢 STATUS ‧₊˚", None, []),
    ("rules", "˚₊‧ 🫧 RULES & REMINDERS ‧₊˚", "🫧 ˚｡ THE EMERALD CITY ｡˚ 🫧", [
        ("˚₊📖・the-grimmerie", "news", None, "📖・the-grimmerie"),
        ("˚₊🧹・naughty-list", "news", "Warnings and reminders from the Wizard's Guard.", None),
    ]),
    ("shop", "˚₊‧ 💎 PURCHASE HERE ‧₊˚", None, [
        ("˚₊🎛️・panel", "news", None, None),
        ("˚₊💳・payment", "news", "The owner posts payment methods here.", None),
        ("˚₊📣・oz-announcements", "news", None, "📣・oz-announcements"),
        ("˚₊🎁・discounts", "news", "Sales and offers land here.", None),
        ("˚₊🗞️・updates", "news", "Release notes and changes.", None),
    ]),
    ("holiday", "❄️‧ WICKED HOLIDAY ‧❄️", None, [
        ("❄️・holiday-news", "news", "Seasonal events in the Emerald City.", None),
        ("🎄・holiday-chat", "chat", "Share your holiday plans!", None),
        ("🎅・holiday-members", "chat", "Festive fits and member fun.", None),
    ]),
    ("tickets", "˚₊‧ 💚 TICKET HELP ‧₊˚", "🪄 ˚｡ THE WIZARD'S OFFICE ｡˚ 🪄", []),
    ("scripts", "˚₊‧ 🪄 SCRIPTING ‧₊˚", None, [
        ("˚₊📚・scripting-resources", "news", "Guides and resources.", None),
        ("˚₊📜・script-list", "news", "Available scripts are listed here.", None),
        ("˚₊✨・main-script", "news", None, None),
        ("˚₊🎨・skin-changer", "news", None, None),
    ]),
    ("giveaways", "˚₊‧ 🎁 GIVEAWAYS ‧₊˚", None, [
        ("˚₊🎁・giveaway", "news", "Giveaways are posted here.", None),
        ("˚₊🏆・giveaway-proof", "news", "Winners and proof.", None),
    ]),
    ("media", "˚₊‧ 🌸 SHOWCASE & PACKS ‧₊˚", None, [
        ("˚₊✨・showcase", "chat", "Show off your setup.", None),
        ("˚₊🌸・pink-and-green-pics", "chat", None, "🌸・pink-and-green-pics"),
        ("˚₊⚙️・settings-pack", "news", "Settings packs.", None),
        ("˚₊📦・script-pack", "news", "Script packs.", None),
    ]),
    ("vouches", "˚₊‧ ⭐ VOUCHES ‧₊˚", None, [
        ("˚₊⭐・vouches", "chat", "Leave your honest review here.", None),
    ]),
    ("chat", "˚₊‧ 💗 SHIZ COMMONS ‧₊˚", "💚 ˚｡ SHIZ COMMONS ｡˚ 💚", [
        ("˚₊💡・suggestions", "chat", "Tell us what Oz needs.", None),
        ("˚₊💗・general", "chat", None, "💗・general"),
        ("˚₊🤖・bot-commands", "chat", None, "🤖・clockwork-commands"),
    ]),
    ("services", "˚₊‧ 🎨 SERVICES ‧₊˚", None, [
        ("˚₊🖼️・thumbnails", "chat", "Thumbnail requests and examples.", None),
    ]),
]
STATUSES = {"working": "🟢・status-working", "updating": "🟡・status-updating", "down": "🔴・status-down"}


def same(a: str, b: str | None) -> bool:
    """Exact match, ignoring the invisible emoji selector Discord may drop."""
    return b is not None and a.replace("\ufe0f", "") == b.replace("\ufe0f", "")


def find_status(guild: discord.Guild) -> discord.VoiceChannel | None:
    return next((c for c in guild.voice_channels if any(same(c.name, n) for n in STATUSES.values())), None)


@bot.tree.command(description="Decorate the whole server in pink and green")
@app_commands.guild_only()
@app_commands.default_permissions(administrator=True)
@app_commands.describe(wipe="Delete the existing channels first (server owner only, permanent)")
async def design(interaction: discord.Interaction, wipe: bool = False) -> None:
    if not wipe:
        await interaction.response.defer(ephemeral=True, thinking=True)
        await decorate(interaction)
    elif interaction.user.id != interaction.guild.owner_id:
        await reply(interaction, "Only the server owner can wipe channels.")
    else:
        await interaction.response.send_message(
            "⚠️ This permanently deletes every channel and category except this one, including "
            "all messages, open tickets and saved transcripts. Roles and members stay.",
            view=ConfirmWipe(), ephemeral=True)


async def wipe_channels(guild: discord.Guild, keep_id: int) -> list[str]:
    """Delete everything except one channel. Returns the names Discord refused to delete."""
    failed, gone = [], []
    for channel in list(guild.channels):
        if channel.id == keep_id:
            continue
        try:
            await channel.delete(reason="/design wipe")
            gone.append(channel.id)
        except discord.NotFound:
            gone.append(channel.id)
        except discord.HTTPException:  # no access, or required by a Community server
            failed.append(channel.name)
    for _ in range(100):  # wait for the cache to catch up before rebuilding
        if not any(guild.get_channel(i) for i in gone):
            return failed
        await asyncio.sleep(0.1)
    raise RuntimeError("Discord has not confirmed the deletions yet. Run /design again.")


class ConfirmWipe(discord.ui.View):
    def __init__(self) -> None:
        super().__init__(timeout=60)

    @discord.ui.button(label="Yes, delete and redesign", emoji="🧹", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        self.stop()
        await interaction.response.defer(ephemeral=True, thinking=True)
        failed = await wipe_channels(interaction.guild, interaction.channel_id)
        if failed:
            await reply(interaction, f"Couldn't delete: {', '.join(failed)[:1500]}")
        await decorate(interaction)

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        self.stop()
        await interaction.response.edit_message(content="Nothing was deleted.", view=None)


async def decorate(interaction: discord.Interaction) -> None:
    guild = interaction.guild
    staff = await build_oz(guild)
    cfg = guild_cfg(guild)
    student = guild.get_role(cfg["student_role"])

    Over = discord.PermissionOverwrite
    hidden = Over(view_channel=False)
    read = Over(view_channel=True, send_messages=False, read_message_history=True)
    talk = Over(view_channel=True, send_messages=True, read_message_history=True)
    me = Over(view_channel=True, send_messages=True, embed_links=True,
              attach_files=True, read_message_history=True)
    access = {
        "news": {guild.default_role: hidden, student: read, staff: talk, guild.me: me},
        "chat": {guild.default_role: hidden, student: talk, staff: talk, guild.me: me},
    }

    cats = {}
    for position, (key, title, old, channels) in enumerate(LAYOUT):
        cat = discord.utils.find(lambda c: same(c.name, title) or same(c.name, old), guild.categories)
        cat = cat or await guild.create_category(title)
        await cat.edit(name=title, position=position)
        cats[key] = cat
        for name, mode, card, previous in channels:
            channel = discord.utils.find(
                lambda c: same(c.name, name) or same(c.name, previous), guild.text_channels)
            if channel is None:
                channel = await guild.create_text_channel(name, category=cat, overwrites=access[mode])
            else:
                await channel.edit(name=name, category=cat)
            if card:
                label = name.split("・", 1)[1].replace("-", " ")
                await show(channel, label.upper(), "Emerald City", f"✨ {label.title()}", card,
                           PINK if position % 2 else EMERALD)

    for key, cat in (("welcome", "rules"), ("verify", "rules"), ("ticket_panel", "tickets"), ("logs", "tickets")):
        await guild.get_channel(cfg[key]).edit(category=cats[cat])

    see = {guild.default_role: hidden, student: Over(view_channel=True),
           staff: Over(view_channel=True), guild.me: Over(view_channel=True)}
    if find_status(guild) is None:
        locked = {guild.default_role: Over(view_channel=True, connect=False),
                  guild.me: Over(view_channel=True, connect=True)}
        await guild.create_voice_channel(STATUSES["working"], category=cats["status"], overwrites=locked)
    if not discord.utils.get(guild.voice_channels, name="🎀 Ozdust Ballroom"):
        await guild.create_voice_channel("🎀 Ozdust Ballroom", category=cats["chat"], overwrites=see)

    def channel_named(end: str) -> discord.TextChannel:
        full = next(n for *_, chans in LAYOUT for n, *_ in chans if n.endswith(f"・{end}"))
        return discord.utils.find(lambda c: same(c.name, full), guild.text_channels)

    rules, news, general = map(channel_named, ("the-grimmerie", "oz-announcements", "general"))
    verify = guild.get_channel(cfg["verify"])
    await show(guild.get_channel(cfg["welcome"]), "WELCOME TO OZ", "pink goes good with green",
               "🫧 Welcome to the Emerald City",
               f"New here? Enroll in {verify.mention} to unlock the server.", PINK)
    await show(rules, "THE GRIMMERIE", "house rules", "📖 House Rules",
               "💗 Be kind.\n💚 No spam or self-promo.\n💗 Keep it safe for everyone.\n"
               "💚 Listen to the Wizard's Guard.", EMERALD)
    await show(news, "ANNOUNCEMENTS", "news from the Emerald City", "📣 Hear ye, Oz",
               "Server news and events land here.", PINK)
    await show(general, "SHIZ COMMONS", "come say hi", "💗 General Chat",
               "Introduce yourself! Are you more pink or green today?", EMERALD)
    await show(verify, "SHIZ UNIVERSITY", "enrollment is open", "🪄 Shiz University Enrollment",
               "Press the button and type the spell to unlock Oz.", PINK, VerifyView())
    await show(guild.get_channel(cfg["ticket_panel"]), "ASK THE WIZARD", "private help desk",
               "💚 Ask the Wizard", "Need help? Open a private ticket below.", EMERALD, TicketView())
    await show(channel_named("panel"), "CONTROL PANEL", "everything in one place", "🎛️ Oz Control Panel",
               "Enroll, open a ticket or get sorted.", PINK, hub_view())
    for key, name in (("main", "main-script"), ("skin", "skin-changer")):
        await show(channel_named(name), *script_card(key))
    await reply(interaction, f"✨ Oz is decorated! Say hi in {general.mention}.")


@bot.tree.command(description="Change the server status channel")
@app_commands.guild_only()
@app_commands.default_permissions(manage_guild=True)
@app_commands.choices(state=[app_commands.Choice(name=k, value=k) for k in STATUSES])
async def status(interaction: discord.Interaction, state: str) -> None:
    channel = find_status(interaction.guild)
    if channel is None:
        await reply(interaction, "Run /design first.")
        return
    await interaction.response.defer(ephemeral=True, thinking=True)
    await channel.edit(name=STATUSES[state])  # Discord limits renames to about 2 per 10 minutes
    await reply(interaction, f"Status set to {state}.")


@bot.tree.command(description="Put a panel in any channel")
@app_commands.guild_only()
@app_commands.default_permissions(administrator=True)
@app_commands.describe(title="Custom panels only", message="Custom panels only",
                       link="Custom panels only: adds a button that opens this https link")
@app_commands.choices(kind=[app_commands.Choice(name=n, value=v) for n, v in (
    ("everything", "all"), ("verify", "verify"), ("tickets", "ticket"), ("main script", "main"),
    ("skin changer", "skin"), ("custom", "custom"))])
async def panel(interaction: discord.Interaction, kind: str, channel: discord.TextChannel,
                title: app_commands.Range[str, 1, 200] | None = None,
                message: app_commands.Range[str, 1, 2000] | None = None,
                link: app_commands.Range[str, 1, 500] | None = None) -> None:
    await interaction.response.defer(ephemeral=True, thinking=True)
    if kind == "custom":
        if not title or not message:
            await reply(interaction, "A custom panel needs a title and a message.")
            return
        if link and not link.startswith("https://"):
            await reply(interaction, "The link must start with https://")
            return
        view = None
        if link:
            view = discord.ui.View(timeout=None)
            view.add_item(discord.ui.Button(label="Open", emoji="✨", url=link))
        card = ("OZ PANEL", "Emerald City", title, message, PINK, view)
    else:
        if not guild_cfg(interaction.guild):
            await reply(interaction, "Run /design first.")
            return
        card = {
            "all": ("CONTROL PANEL", "everything in one place", "🎛️ Oz Control Panel",
                    "Enroll, open a ticket or get sorted.", PINK, hub_view()),
            "verify": ("SHIZ UNIVERSITY", "enrollment is open", "🪄 Shiz University Enrollment",
                       "Press the button and type the spell to unlock Oz.", PINK, VerifyView()),
            "ticket": ("ASK THE WIZARD", "private help desk", "💚 Ask the Wizard",
                       "Need help? Open a private ticket below.", EMERALD, TicketView()),
            "main": script_card("main"),
            "skin": script_card("skin"),
        }[kind]
    try:
        await show(channel, *card)
    except discord.Forbidden:
        await reply(interaction, f"I can't post in {channel.mention}. Check my permissions there.")
        return
    await reply(interaction, f"Panel is up in {channel.mention}.")


@bot.tree.command(description="Find out if you're more Glinda or Elphaba")
async def sorting(interaction: discord.Interaction) -> None:
    pink = random.randint(0, 100)
    name, colour = ("Glinda 🫧", PINK) if pink >= 50 else ("Elphaba 🧹", EMERALD)
    await interaction.response.send_message(embed=embed(
        f"You're giving {name}", f"{pink}% pink · {100 - pink}% green", colour))


@bot.tree.command(description="Send a themed announcement")
@app_commands.guild_only()
@app_commands.default_permissions(manage_guild=True)
async def announce(interaction: discord.Interaction, channel: discord.TextChannel,
                   title: app_commands.Range[str, 1, 200],
                   message: app_commands.Range[str, 1, 2000]) -> None:
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        e = embed(f"📣 {title}", message)
        e.set_image(url="attachment://banner.png")
        await channel.send(embed=e, file=await banner_file("ANNOUNCEMENT", "news from the Emerald City"))
    except discord.Forbidden:
        await reply(interaction, "I can't post in that channel.")
        return
    await reply(interaction, "Announced! 🫧")


@bot.tree.error
async def on_app_error(interaction: discord.Interaction, error: app_commands.AppCommandError) -> None:
    logging.error("Command failed", exc_info=error)
    await reply(interaction, "🧹 Something went wrong. Check my permissions and the console.")


def run_bot(token: str) -> None:
    bot.run(token, root_logger=True)


if __name__ == "__main__":
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise SystemExit("Set the DISCORD_TOKEN environment variable first.")
    bot.run(token, root_logger=True)
