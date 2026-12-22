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
    e = discord.Embed(title=title, description=text, colour=colour)
    e.set_footer(text="🫧 pink goes good with green 💚")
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


# ---------------------------------------------------------------- bot

class WickedBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.members = True
        intents.message_content = True  # needed for transcripts
        super().__init__(command_prefix=commands.when_mentioned, intents=intents,
                         allowed_mentions=discord.AllowedMentions(everyone=False, roles=False))

    async def setup_hook(self) -> None:
        for view in (VerifyView(), TicketView(), CloseView()):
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
        await channel.send(member.mention, embed=e)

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
    guild = interaction.guild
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
    await reply(interaction, f"✨ Oz is ready. Give your helpers the {staff.mention} role.")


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
    try:
        await channel.send(embed=embed(f"📣 {title}", message))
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
