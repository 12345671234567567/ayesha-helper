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

ROSE = discord.Colour(0xD4A5A0)
SAGE = discord.Colour(0xA8B5A0)

CONFIG_PATH = Path(__file__).with_name("config.json")
STUDENT_ROLE = "୨୧ member"
STAFF_ROLE = "✦ Staff"
NAMES = {
    "welcome": "˚₊・welcome",
    "verify": "˚₊・verify",
    "ticket_panel": "˚₊・help-desk",
    "logs": "˚₊・logs",
    "tickets": "Tickets",
}
OLD_NAMES = {
    "student_role": ("୨୧ Bunnies & MYs", "Shiz Student"),
    "staff_role": ("Wizard's Guard",),
    "welcome": ("welcome", "˚₊・welcome", "˚₊・welcome-to-oz"),
    "verify": ("˚₊・verify", "˚₊・shiz-enrollment",),
    "ticket_panel": ("˚₊・help-desk", "˚₊・ask-the-wizard",),
    "logs": ("˚₊・logs", "˚₊・grimmerie-logs",),
    "tickets": ("Tickets", "Emerald City Tickets"),
}


def plain(name: str) -> str:
    """A name or title without emoji and leading decoration."""
    kept = "".join(c for c in name if not (0x1F000 <= ord(c) <= 0x1FAFF
                   or ord(c) in (0x2600, 0x2601, 0x2699, 0x26A0, 0x2728, 0x2744, 0x2B50, 0xFE0F)))
    return kept.lstrip("˚₊ ")


def find_old(items, key: str):
    old = {plain(n) for n in OLD_NAMES[key]}
    return discord.utils.find(lambda x: plain(x.name) in old, items)


OLD_HEADINGS = {
    "Welcome": ("Welcome, cutie", "Welcome to the Emerald City"),
    "Latest News": ("Hear ye, Oz",),
    "Get Verified": ("Shiz University Enrollment",),
    "Help Desk": ("Ask the Wizard",),
    "Control Panel": ("Oz Control Panel",),
    "Warnings": ("Naughty List",),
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


def embed(title: str, text: str, colour: discord.Colour = ROSE) -> discord.Embed:
    ribbon = "⋆ ˚｡⋆୨୧˚ ˚୨୧⋆｡˚ ⋆"
    e = discord.Embed(title=title, description=f"{ribbon}\n{text}\n{ribbon}", colour=colour)
    e.set_footer(text="⋆｡‧˚ʚ soft days ɞ˚‧｡⋆")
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

def draw_banner(title: str, subtitle: str) -> io.BytesIO:
    """Soft sunset wash with a crescent moon, thin frame and small stars."""
    w, h = 2400, 720  # drawn at double size, then shrunk for smooth edges
    stops = [(246, 238, 228), (232, 204, 198), (190, 199, 178)]  # cream, blush, sage
    ink, cream = (92, 74, 68), (255, 251, 245)
    img = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)
    for x in range(w):
        t = x / (w - 1) * 2
        i = min(int(t), 1)
        draw.line([(x, 0), (x, h)],
                  fill=tuple(round(a + (b - a) * (t - i)) for a, b in zip(stops[i], stops[i + 1])))
    art = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(title)  # same title, same artwork
    for _ in range(70):
        x, y, r = rng.randrange(w), rng.randrange(h), rng.randrange(5, 22)
        art.polygon([(x, y - r), (x + r / 6, y - r / 6), (x + r, y), (x + r / 6, y + r / 6),
                     (x, y + r), (x - r / 6, y + r / 6), (x - r, y), (x - r / 6, y - r / 6)],
                    fill=(*cream, rng.randrange(150, 255)))
    moon = Image.new("L", (w, h), 0)
    mask = ImageDraw.Draw(moon)
    mask.ellipse([190, 190, 450, 450], fill=255)
    mask.ellipse([265, 155, 525, 415], fill=0)
    img.paste(Image.new("RGB", (w, h), cream), mask=moon)
    for x, y, r in ((1980, 560, 120), (2130, 520, 150), (2290, 575, 115), (2150, 610, 135)):
        art.ellipse([x - r, y - r, x + r, y + r], fill=(*cream, 120))  # cloud
    art.rectangle([45, 45, w - 45, h - 45], outline=(*cream, 255), width=5)
    art.rectangle([65, 65, w - 65, h - 65], outline=(*cream, 150), width=2)
    for text, y, size, colour in ((title.lower(), 330, 140, ink), (subtitle, 460, 56, (135, 108, 100))):
        spaced = " ".join(text) if size > 100 else text
        font = ImageFont.load_default(size)
        while draw.textlength(spaced, font=font) > w - 1100 and size > 40:
            size -= 6
            font = ImageFont.load_default(size)
        art.text((w / 2, y), spaced, font=font, fill=colour, anchor="mm")
    out = io.BytesIO()
    img.resize((1200, 360), Image.LANCZOS).save(out, "PNG")
    out.seek(0)
    return out


async def banner_file(title: str, subtitle: str) -> discord.File:
    data = await asyncio.to_thread(draw_banner, title, subtitle)
    return discord.File(data, filename="banner.png")


# ---------------------------------------------------------------- verify

class VerifyModal(discord.ui.Modal, title="Member Verification"):
    def __init__(self) -> None:
        super().__init__()
        self.code = f"ID-{random.randint(1000, 9999)}"
        self.answer = discord.ui.TextInput(label=f"Type this code: {self.code}", max_length=10)
        self.add_item(self.answer)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        if self.answer.value.strip().upper() != self.code:
            await reply(interaction, "That code did not match. Press the button and try again.")
            return
        role = interaction.guild.get_role(guild_cfg(interaction.guild).get("student_role", 0))
        if role is None:
            await reply(interaction, "The member role is missing. Ask an admin to run /setup or /setverifyrole.")
            return
        try:
            await interaction.user.add_roles(role, reason="Passed verification")
        except discord.Forbidden:
            await reply(interaction, "I can't give that role. Move my role above it in Server Settings.")
            return
        await reply(interaction, "You're verified! Welcome in.")
        await log(interaction.guild, embed("Member verified", interaction.user.mention, SAGE))


class VerifyView(discord.ui.View):
    def __init__(self) -> None:
        super().__init__(timeout=None)

    @discord.ui.button(label="Verify me",
                       style=discord.ButtonStyle.success, custom_id="wicked:verify")
    async def verify(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        if interaction.user.get_role(guild_cfg(interaction.guild).get("student_role", 0)):
            await reply(interaction, "You're already verified!")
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

    @discord.ui.button(label="Yes, close it", style=discord.ButtonStyle.danger)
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
            embed("Ticket closed", f"`{channel.name}` closed by {interaction.user.mention}", SAGE),
            discord.File(data, filename=f"{channel.name}.txt"),
        )
        if not saved:
            await reply(interaction, "I couldn't save the transcript, so the ticket stays open.")
            return
        await channel.delete(reason=f"Ticket closed by {interaction.user}")


class CloseView(discord.ui.View):
    def __init__(self) -> None:
        super().__init__(timeout=None)

    @discord.ui.button(label="Close ticket",
                       style=discord.ButtonStyle.danger, custom_id="wicked:close")
    async def close(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        if interaction.user.id != ticket_owner(interaction.channel) and not is_staff(interaction.user):
            await reply(interaction, "Only the ticket owner or staff can close this.")
            return
        await interaction.response.send_message("Close this ticket?", view=ConfirmClose(), ephemeral=True)


class TicketView(discord.ui.View):
    def __init__(self) -> None:
        super().__init__(timeout=None)

    @discord.ui.button(label="Open a ticket",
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
            embed=embed("Your ticket is open", "Tell us what you need help with."),
            view=CloseView(),
            allowed_mentions=discord.AllowedMentions(users=True, roles=True),
        )
        await reply(interaction, f"Your ticket is ready: {channel.mention}")


# ---------------------------------------------------------------- all-in-one panel

class SortingButton(discord.ui.Button):
    def __init__(self) -> None:
        super().__init__(label="Sun or moon?",
                         style=discord.ButtonStyle.secondary, custom_id="wicked:sorting")

    async def callback(self, interaction: discord.Interaction) -> None:
        pink = random.randint(0, 100)
        name = "sun" if pink >= 50 else "moon"
        await reply(interaction, f"Your vibe is {name}: {pink}% sunny, {100 - pink}% dreamy.")


# panel key: (environment variable, banner title, banner subtitle, heading, text)
SCRIPTS = {
    "main": ("MAIN_SCRIPT", "MAIN SCRIPT", "ready when you are", "Main Script Panel",
             "Press the button to get the main script."),
    "skin": ("SKIN_SCRIPT", "SKIN CHANGER", "make it yours", "Skin Changer Panel",
             "Press the button to get the skin changer."),
}


class ScriptButton(discord.ui.Button):
    def __init__(self, key: str) -> None:
        super().__init__(label="Get script",
                         style=discord.ButtonStyle.success, custom_id=f"wicked:script:{key}")
        self.key = key

    async def callback(self, interaction: discord.Interaction) -> None:
        cfg = guild_cfg(interaction.guild)
        if not (is_staff(interaction.user) or interaction.user.get_role(cfg.get("student_role", 0))):
            await reply(interaction, "Get verified first. If you have, ask an admin to run /design.")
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
    return title, subtitle, heading, text, ROSE if key == "skin" else SAGE, script_view(key)


def hub_view() -> discord.ui.View:
    """Enroll, ticket and sorting buttons on one message."""
    view = discord.ui.View(timeout=None)
    view.add_item(VerifyView().children[0])
    view.add_item(TicketView().children[0])
    view.add_item(SortingButton())
    return view


# ---------------------------------------------------------------- bot

class AestheticBot(commands.Bot):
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
            type=discord.ActivityType.watching, name="the clouds go by"))

    async def on_member_join(self, member: discord.Member) -> None:
        cfg = guild_cfg(member.guild)
        channel = member.guild.get_channel(cfg.get("welcome", 0))
        if not isinstance(channel, discord.TextChannel):
            return
        verify = f"<#{cfg.get('verify', 0)}>"
        e = embed("Someone new is here ⋆",
                  f"Welcome to **{member.guild.name}**, {member.mention}!\n"
                  f"Head to {verify} to get verified.")
        e.set_thumbnail(url=member.display_avatar.url)
        e.add_field(name="Member number", value=str(member.guild.member_count))
        e.set_image(url="attachment://banner.png")
        await channel.send(member.mention, embed=e,
                           file=await banner_file("WELCOME", "so happy you are here"))

    async def on_member_remove(self, member: discord.Member) -> None:
        await log(member.guild, embed("Goodbye", f"**{member}** left the server.", SAGE))


bot = AestheticBot()


async def get_role(guild: discord.Guild, key: str, name: str, colour: discord.Colour) -> discord.Role:
    role = (guild.get_role(guild_cfg(guild).get(key, 0)) or discord.utils.get(guild.roles, name=name)
            or find_old(guild.roles, key))
    if role is None:
        return await guild.create_role(name=name, colour=colour)
    await role.edit(name=name, colour=colour)
    return role


async def get_channel(guild: discord.Guild, key: str, overwrites: dict) -> discord.TextChannel:
    channel = (guild.get_channel(guild_cfg(guild).get(key, 0))
               or discord.utils.get(guild.text_channels, name=NAMES[key])
               or find_old(guild.text_channels, key))
    if channel is None:
        return await guild.create_text_channel(NAMES[key], overwrites=overwrites)
    await channel.edit(name=NAMES[key])
    return channel


async def post_panel(channel: discord.TextChannel, e: discord.Embed, view: discord.ui.View) -> None:
    async for message in channel.history(limit=20):
        if message.author == channel.guild.me and message.components:
            return
    await channel.send(embed=e, view=view)


@bot.tree.command(name="setverifyrole", description="Set the role granted when members verify")
@app_commands.guild_only()
@app_commands.default_permissions(administrator=True)
@app_commands.describe(role="The role to give verified members")
async def set_verify_role(interaction: discord.Interaction, role: discord.Role) -> None:
    guild = interaction.guild
    if role >= guild.me.top_role:
        await reply(interaction, f"Move my top role above {role.mention} in Server Settings first.")
        return
    if role.is_default():
        await reply(interaction, "You can't use `@everyone` as the verify role.")
        return

    await interaction.response.defer(ephemeral=True, thinking=True)
    gid = str(guild.id)
    cfg = dict(config.get(gid, {}))
    old_role = guild.get_role(cfg.get("student_role", 0))
    cfg["student_role"] = role.id
    config[gid] = cfg
    save_config()

    verify_ch = guild.get_channel(cfg.get("verify", 0))
    if isinstance(verify_ch, discord.TextChannel):
        if old_role and old_role != role:
            await verify_ch.set_permissions(old_role, overwrite=None)
        await verify_ch.set_permissions(role, view_channel=False)

    panel_ch = guild.get_channel(cfg.get("ticket_panel", 0))
    if isinstance(panel_ch, discord.TextChannel):
        if old_role and old_role != role:
            await panel_ch.set_permissions(old_role, overwrite=None)
        await panel_ch.set_permissions(role, view_channel=True, send_messages=False, read_message_history=True)

    await reply(interaction, f"Verify role set to {role.mention}.")


@bot.tree.command(description="Create the roles, channels and panels")
@app_commands.guild_only()
@app_commands.default_permissions(administrator=True)
async def setup(interaction: discord.Interaction) -> None:
    await interaction.response.defer(ephemeral=True, thinking=True)
    staff = await build_oz(interaction.guild)
    await reply(interaction, f"Setup is ready. Give your helpers the {staff.mention} role.")


async def build_oz(guild: discord.Guild) -> discord.Role:
    saved_student_id = guild_cfg(guild).get("student_role", 0)
    student = guild.get_role(saved_student_id) if saved_student_id else None
    if student is None:
        student = await get_role(guild, "student_role", STUDENT_ROLE, ROSE)
    staff = await get_role(guild, "staff_role", STAFF_ROLE, SAGE)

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
                or find_old(guild.categories, "tickets")
                or await guild.create_category(NAMES["tickets"], overwrites={
                    guild.default_role: hidden, staff: read_only, guild.me: me}))

    await category.edit(name=NAMES["tickets"])

    config[str(guild.id)] = {
        **guild_cfg(guild),
        "student_role": student.id, "staff_role": staff.id, "welcome": welcome.id,
        "verify": verify.id, "ticket_panel": panel.id, "logs": logs.id, "tickets": category.id,
    }
    save_config()

    await post_panel(verify, embed("Get Verified",
                                   "Press the button and type the code to unlock the server."), VerifyView())
    await post_panel(panel, embed("Help Desk",
                                  "Need help? Open a private ticket below.", SAGE), TicketView())
    return staff


async def show(channel: discord.TextChannel, title: str, subtitle: str, heading: str, text: str,
               colour: discord.Colour, view: discord.ui.View | None = None) -> None:
    """Post a bannered card, or restyle the one already there."""
    e = embed(heading, text, colour)
    e.set_image(url="attachment://banner.png")
    file = await banner_file(title, subtitle)
    extra = {"view": view} if view else {}
    titles = {plain(t) for t in (heading, *OLD_HEADINGS.get(heading, ()))}
    cards = [m async for m in channel.history(limit=50)
             if m.author == channel.guild.me and m.embeds and plain(m.embeds[0].title or "") in titles]
    if not cards:
        await channel.send(embed=e, file=file, **extra)
        return
    await cards[0].edit(embed=e, attachments=[file], **extra)
    for copy in cards[1:]:
        await copy.delete()


# (channel name, access, card text, previous name)
# access: news = staff post, chat = members post
LAYOUT = [
    ("status", "˚₊‧ STATUS ‧₊˚", None, []),
    ("rules", "˚₊‧ RULES & REMINDERS ‧₊˚", "˚₊‧ RULES & REMINDERS ‧₊˚", [
        ("˚₊・rules", "news", None, "˚₊・the-grimmerie"),
        ("˚₊・warnings", "news", "Warnings and reminders from the staff.", "˚₊・naughty-list"),
    ]),
    ("shop", "˚₊‧ PURCHASE HERE ‧₊˚", None, [
        ("˚₊・panel", "news", None, None),
        ("˚₊・payment", "news", "The owner posts payment methods here.", None),
        ("˚₊・announcements", "news", None, "˚₊・oz-announcements"),
        ("˚₊・discounts", "news", "Sales and offers land here.", None),
        ("˚₊・updates", "news", "Release notes and changes.", None),
    ]),
    ("holiday", "˚₊‧ WINTER MOOD ‧₊˚", "‧ WICKED HOLIDAY ‧", [
        ("˚₊・holiday-news", "news", "Seasonal events and surprises.", None),
        ("˚₊・holiday-chat", "chat", "Share your holiday plans!", None),
        ("˚₊・holiday-members", "chat", "Festive fits and member fun.", None),
    ]),
    ("tickets", "˚₊‧ TICKET HELP ‧₊˚", "˚₊‧ TICKET HELP ‧₊˚", []),
    ("scripts", "˚₊‧ ✦ SCRIPTING ‧₊˚", "˚₊‧ SCRIPTING ‧₊˚", [
        ("˚₊・scripting-resources", "news", "Guides and resources.", None),
        ("˚₊・script-list", "news", "Available scripts are listed here.", None),
        ("˚₊・main-script", "news", None, None),
        ("˚₊・skin-changer", "news", None, None),
    ]),
    ("giveaways", "˚₊‧ GIVEAWAYS ‧₊˚", None, [
        ("˚₊・giveaway", "news", "Giveaways are posted here.", None),
        ("˚₊・giveaway-proof", "news", "Winners and proof.", None),
    ]),
    ("media", "˚₊‧ SHOWCASE & PACKS ‧₊˚", "˚₊‧ SHOWCASE & PACKS ‧₊˚", [
        ("˚₊・showcase", "chat", "Show off your setup.", None),
        ("˚₊・photo-dump", "chat", None, "˚₊・pink-and-green-pics"),
        ("˚₊・settings-pack", "news", "Settings packs.", None),
        ("˚₊・script-pack", "news", "Script packs.", None),
    ]),
    ("vouches", "˚₊‧ VOUCHES ‧₊˚", None, [
        ("˚₊・vouches", "chat", "Leave your honest review here.", None),
    ]),
    ("chat", "˚₊‧ THE LOUNGE ‧₊˚", "˚₊‧ SHIZ COMMONS ‧₊˚", [
        ("˚₊・suggestions", "chat", "Tell us what you want to see.", None),
        ("˚₊・general", "chat", None, "˚₊・general"),
        ("˚₊・bot-commands", "chat", None, "˚₊・clockwork-commands"),
    ]),
    ("services", "˚₊‧ SERVICES ‧₊˚", None, [
        ("˚₊・thumbnails", "chat", "Thumbnail requests and examples.", None),
    ]),
]
STATUSES = {"working": "˚₊・status-working", "updating": "˚₊・status-updating", "down": "˚₊・status-down"}


def same(a: str, b: str | None) -> bool:
    """Exact match, ignoring emoji and leading decoration."""
    return b is not None and plain(a) == plain(b)


def words(name: str) -> str:
    return "".join(c for c in name.lower() if "a" <= c <= "z")


def find_status(guild: discord.Guild) -> discord.VoiceChannel | None:
    return next((c for c in guild.voice_channels if any(same(c.name, n) for n in STATUSES.values())), None)


@bot.tree.command(description="Decorate the whole server in a soft aesthetic")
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
            "This permanently deletes every channel and category except this one, including "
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

    @discord.ui.button(label="Yes, delete and redesign", style=discord.ButtonStyle.danger)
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
        cat = discord.utils.find(lambda c: words(c.name) in {words(title), words(old or title)}, guild.categories)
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
                label = name.split("˚₊・", 1)[1].replace("-", " ")
                await show(channel, label.upper(), "soft days", f"{label.title()}", card,
                           ROSE if position % 2 else SAGE)

    for key, cat in (("welcome", "rules"), ("verify", "rules"), ("ticket_panel", "tickets"), ("logs", "tickets")):
        await guild.get_channel(cfg[key]).edit(category=cats[cat])

    status_channel = find_status(guild)
    if status_channel:
        state = next(n for n in STATUSES.values() if status_channel.name.endswith(n.split("・")[1]))
        await status_channel.edit(name=state)

    see = {guild.default_role: hidden, student: Over(view_channel=True),
           staff: Over(view_channel=True), guild.me: Over(view_channel=True)}
    if find_status(guild) is None:
        locked = {guild.default_role: Over(view_channel=True, connect=False),
                  guild.me: Over(view_channel=True, connect=True)}
        await guild.create_voice_channel(STATUSES["working"], category=cats["status"], overwrites=locked)
    voice = discord.utils.find(lambda c: plain(c.name) in ("listening-room", "Ozdust Ballroom"),
                               guild.voice_channels)
    if voice:
        await voice.edit(name="listening-room")
    else:
        await guild.create_voice_channel("Ozdust Ballroom", category=cats["chat"], overwrites=see)

    def channel_named(end: str) -> discord.TextChannel:
        full = next(n for *_, chans in LAYOUT for n, *_ in chans if n.endswith(f"˚₊・{end}"))
        return discord.utils.find(lambda c: same(c.name, full), guild.text_channels)

    rules, news, general = map(channel_named, ("rules", "announcements", "general"))
    verify = guild.get_channel(cfg["verify"])
    await show(guild.get_channel(cfg["welcome"]), "WELCOME", "soft days",
               "Welcome",
               f"New here? Verify in {verify.mention} to unlock the server.", ROSE)
    await show(rules, "RULES", "read me first", "House Rules",
               "Be kind.\nNo spam or self-promo.\nKeep it safe for everyone.\n"
               "Listen to the staff.", SAGE)
    await show(news, "ANNOUNCEMENTS", "the latest", "Latest News",
               "Server news and events land here.", ROSE)
    await show(general, "THE LOUNGE", "come say hi", "General Chat",
               "Introduce yourself! What are you listening to?", SAGE)
    await show(verify, "VERIFY", "tap the button below", "Get Verified",
               "Press the button and type the code to unlock the server.", ROSE, VerifyView())
    await show(guild.get_channel(cfg["ticket_panel"]), "HELP DESK", "private tickets",
               "Help Desk", "Need help? Open a private ticket below.", SAGE, TicketView())
    await show(channel_named("panel"), "CONTROL PANEL", "everything in one place", "Control Panel",
               "Verify, open a ticket or get sorted.", ROSE, hub_view())
    for key, name in (("main", "main-script"), ("skin", "skin-changer")):
        await show(channel_named(name), *script_card(key))
    await reply(interaction, f"All decorated! Say hi in {general.mention}.")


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
            view.add_item(discord.ui.Button(label="Open", url=link))
        card = ("PANEL", "soft days", title, message, ROSE, view)
    else:
        if not guild_cfg(interaction.guild):
            await reply(interaction, "Run /design first.")
            return
        card = {
            "all": ("CONTROL PANEL", "everything in one place", "Control Panel",
                    "Verify, open a ticket or get sorted.", ROSE, hub_view()),
            "verify": ("VERIFY", "tap the button below", "Get Verified",
                       "Press the button and type the code to unlock the server.", ROSE, VerifyView()),
            "ticket": ("HELP DESK", "private tickets", "Help Desk",
                       "Need help? Open a private ticket below.", SAGE, TicketView()),
            "main": script_card("main"),
            "skin": script_card("skin"),
        }[kind]
    try:
        await show(channel, *card)
    except discord.Forbidden:
        await reply(interaction, f"I can't post in {channel.mention}. Check my permissions there.")
        return
    await reply(interaction, f"Panel is up in {channel.mention}.")


@bot.tree.command(description="Find out if your vibe is sun or moon")
async def sorting(interaction: discord.Interaction) -> None:
    pink = random.randint(0, 100)
    name, colour = ("sun", ROSE) if pink >= 50 else ("moon", SAGE)
    await interaction.response.send_message(embed=embed(
        f"You're giving {name}", f"{pink}% sunny · {100 - pink}% dreamy", colour))


@bot.tree.command(description="Send a themed announcement")
@app_commands.guild_only()
@app_commands.default_permissions(manage_guild=True)
async def announce(interaction: discord.Interaction, channel: discord.TextChannel,
                   title: app_commands.Range[str, 1, 200],
                   message: app_commands.Range[str, 1, 2000]) -> None:
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        e = embed(f"{title}", message)
        e.set_image(url="attachment://banner.png")
        await channel.send(embed=e, file=await banner_file("ANNOUNCEMENT", "the latest"))
    except discord.Forbidden:
        await reply(interaction, "I can't post in that channel.")
        return
    await reply(interaction, "Announced!")


@bot.tree.error
async def on_app_error(interaction: discord.Interaction, error: app_commands.AppCommandError) -> None:
    logging.error("Command failed", exc_info=error)
    await reply(interaction, "Something went wrong. Check my permissions and the console.")


def run_bot(token: str) -> None:
    bot.run(token, root_logger=True)


if __name__ == "__main__":
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise SystemExit("Set the DISCORD_TOKEN environment variable first.")
    bot.run(token, root_logger=True)
