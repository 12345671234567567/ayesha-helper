import os
import json
import asyncio
import datetime
import random
from pathlib import Path
import discord
from discord import app_commands
from discord.ext import commands

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)
CONFIG_PATH = DATA_DIR / "config.json"

DEFAULT_CONFIG = {
    "welcome_channel_id": None,
    "log_channel_id": None,
    "verify_role_id": None,
    "ticket_category_id": None,
    "support_role_id": None,
    "gamepass_url": None,
    "script_price_label": None,
    "ticket_counter": 0,
    "giveaways": {},
    "warnings": {},
}


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        save_config(DEFAULT_CONFIG.copy())
        return DEFAULT_CONFIG.copy()
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        data = json.load(f)
    for k, v in DEFAULT_CONFIG.items():
        data.setdefault(k, v)
    return data


def save_config(data: dict) -> None:
    with CONFIG_PATH.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


async def send_log(guild: discord.Guild, title: str, description: str, color: int = 0xF8BBD0):
    cfg = load_config()
    log_id = cfg.get("log_channel_id")
    if not log_id:
        return
    channel = guild.get_channel(int(log_id))
    if isinstance(channel, discord.TextChannel):
        embed = discord.Embed(
            title=title,
            description=description,
            color=color,
            timestamp=datetime.datetime.now(datetime.timezone.utc),
        )
        await channel.send(embed=embed)


class VerifyView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Verify",
        style=discord.ButtonStyle.secondary,
        custom_id="ayesha_verify_button",
    )
    async def verify_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        cfg = load_config()
        role_id = cfg.get("verify_role_id")
        if not role_id:
            await interaction.response.send_message(
                "Verify role is not configured yet. Ask an admin to run /setup_verify.",
                ephemeral=True,
            )
            return
        role = interaction.guild.get_role(int(role_id)) if interaction.guild else None
        if not role:
            await interaction.response.send_message("Configured verify role was not found.", ephemeral=True)
            return
        if isinstance(interaction.user, discord.Member):
            if role in interaction.user.roles:
                await interaction.response.send_message("You are already verified.", ephemeral=True)
                return
            await interaction.user.add_roles(role, reason="Button verification")
            await interaction.response.send_message(f"Verified. Assigned {role.mention}.", ephemeral=True)
            if interaction.guild:
                await send_log(
                    interaction.guild,
                    "Member Verified",
                    f"{interaction.user.mention} (`{interaction.user.id}`) received {role.mention}.",
                )


class TicketControlsView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Close Ticket",
        style=discord.ButtonStyle.danger,
        custom_id="ayesha_ticket_close",
    )
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        channel = interaction.channel
        if not isinstance(channel, discord.TextChannel):
            return
        await interaction.response.send_message("Closing ticket in 5 seconds...", ephemeral=False)
        if interaction.guild:
            await send_log(
                interaction.guild,
                "Ticket Closed",
                f"Channel `#{channel.name}` closed by {interaction.user.mention}.",
                color=0xE57373,
            )
        await asyncio.sleep(5)
        await channel.delete(reason=f"Ticket closed by {interaction.user}")


class TicketPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Open Ticket",
        style=discord.ButtonStyle.secondary,
        custom_id="ayesha_ticket_open",
    )
    async def open_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        if not guild:
            return
        cfg = load_config()
        cfg["ticket_counter"] = int(cfg.get("ticket_counter", 0)) + 1
        num = cfg["ticket_counter"]
        save_config(cfg)

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True
            ),
            guild.me: discord.PermissionOverwrite(
                view_channel=True, send_messages=True, manage_channels=True
            ),
        }
        support_role_id = cfg.get("support_role_id")
        if support_role_id:
            role = guild.get_role(int(support_role_id))
            if role:
                overwrites[role] = discord.PermissionOverwrite(
                    view_channel=True, send_messages=True, read_message_history=True
                )

        category = None
        cat_id = cfg.get("ticket_category_id")
        if cat_id:
            ch = guild.get_channel(int(cat_id))
            if isinstance(ch, discord.CategoryChannel):
                category = ch

        channel = await guild.create_text_channel(
            name=f"ticket-{num:04d}-{interaction.user.name[:12]}",
            overwrites=overwrites,
            category=category,
            reason=f"Ticket opened by {interaction.user}",
        )

        gamepass_url = (cfg.get("gamepass_url") or "").strip()
        price_label = (cfg.get("script_price_label") or "").strip()

        desc_lines = [
            f"Opened by {interaction.user.mention}. Staff will respond shortly.",
            "To purchase the script, buy the gamepass below and send proof/screenshot here.",
        ]
        if price_label:
            desc_lines.append(f"Price: **{price_label}**")

        embed = discord.Embed(
            title=f"Ticket #{num:04d}",
            description="\n".join(desc_lines),
            color=0xF8BBD0,
        )

        view = TicketControlsView()
        if gamepass_url.startswith(("http://", "https://")):
            embed.add_field(name="Gamepass Checkout", value=f"[Buy Gamepass]({gamepass_url})", inline=False)
            view.add_item(discord.ui.Button(label="Buy Gamepass", style=discord.ButtonStyle.link, url=gamepass_url))
        else:
            embed.add_field(
                name="Gamepass Checkout",
                value="Not set yet. Ask an admin to run `/setup_gamepass`.",
                inline=False,
            )

        await channel.send(content=interaction.user.mention, embed=embed, view=view)
        await interaction.response.send_message(f"Ticket created: {channel.mention}", ephemeral=True)
        await send_log(
            guild,
            "Ticket Opened",
            f"{interaction.user.mention} opened {channel.mention}.",
        )


class GiveawayView(discord.ui.View):
    def __init__(self, message_id: int):
        super().__init__(timeout=None)
        self.message_id = message_id

    @discord.ui.button(
        label="Enter Giveaway",
        style=discord.ButtonStyle.secondary,
        custom_id="ayesha_giveaway_enter",
    )
    async def enter_giveaway(self, interaction: discord.Interaction, button: discord.ui.Button):
        cfg = load_config()
        key = str(interaction.message.id) if interaction.message else str(self.message_id)
        gw = cfg.get("giveaways", {}).get(key)
        if not gw or gw.get("ended"):
            await interaction.response.send_message("This giveaway has already ended.", ephemeral=True)
            return
        entries = set(gw.get("entries", []))
        uid = interaction.user.id
        if uid in entries:
            entries.remove(uid)
            msg = "Removed your giveaway entry."
        else:
            entries.add(uid)
            msg = "Entered the giveaway."
        gw["entries"] = list(entries)
        cfg["giveaways"][key] = gw
        save_config(cfg)
        await interaction.response.send_message(f"{msg} Total entries: {len(entries)}", ephemeral=True)


class AyeshaCommunityBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        self.add_view(VerifyView())
        self.add_view(TicketPanelView())
        self.add_view(TicketControlsView())
        await self.tree.sync()


bot = AyeshaCommunityBot()


@bot.event
async def on_ready():
    print(f"[BOT] Logged in as {bot.user} (ID: {bot.user.id})")


@bot.event
async def on_member_join(member: discord.Member):
    cfg = load_config()
    ch_id = cfg.get("welcome_channel_id")
    if ch_id:
        channel = member.guild.get_channel(int(ch_id))
        if isinstance(channel, discord.TextChannel):
            embed = discord.Embed(
                title="Welcome",
                description=f"Welcome {member.mention} to **{member.guild.name}**.",
                color=0xF8BBD0,
            )
            embed.set_thumbnail(url=member.display_avatar.url)
            embed.add_field(name="Member Count", value=str(member.guild.member_count), inline=True)
            await channel.send(embed=embed)
    await send_log(member.guild, "Member Joined", f"{member.mention} (`{member.id}`) joined.")


@bot.event
async def on_member_remove(member: discord.Member):
    await send_log(
        member.guild,
        "Member Left",
        f"{member} (`{member.id}`) left the server.",
        color=0xB0BEC5,
    )


# --- Setup Commands ---
@bot.tree.command(name="setup_welcome", description="Set the welcome channel")
@app_commands.checks.has_permissions(administrator=True)
async def setup_welcome(interaction: discord.Interaction, channel: discord.TextChannel):
    cfg = load_config()
    cfg["welcome_channel_id"] = channel.id
    save_config(cfg)
    await interaction.response.send_message(f"Welcome channel set to {channel.mention}.", ephemeral=True)


@bot.tree.command(name="setup_logs", description="Set the moderation/event log channel")
@app_commands.checks.has_permissions(administrator=True)
async def setup_logs(interaction: discord.Interaction, channel: discord.TextChannel):
    cfg = load_config()
    cfg["log_channel_id"] = channel.id
    save_config(cfg)
    await interaction.response.send_message(f"Log channel set to {channel.mention}.", ephemeral=True)


@bot.tree.command(name="setup_verify", description="Configure verified role and post verify panel")
@app_commands.checks.has_permissions(administrator=True)
async def setup_verify(interaction: discord.Interaction, role: discord.Role, channel: discord.TextChannel | None = None):
    cfg = load_config()
    cfg["verify_role_id"] = role.id
    save_config(cfg)
    target = channel or interaction.channel
    embed = discord.Embed(
        title="Verification",
        description=f"Click **Verify** below to receive {role.mention}.",
        color=0xF8BBD0,
    )
    if isinstance(target, discord.TextChannel):
        await target.send(embed=embed, view=VerifyView())
    await interaction.response.send_message(f"Verify role set to {role.mention}.", ephemeral=True)


@bot.tree.command(name="setup_tickets", description="Configure ticket category/support role and post ticket panel")
@app_commands.checks.has_permissions(administrator=True)
async def setup_tickets(
    interaction: discord.Interaction,
    support_role: discord.Role,
    category: discord.CategoryChannel | None = None,
    channel: discord.TextChannel | None = None,
):
    cfg = load_config()
    cfg["support_role_id"] = support_role.id
    cfg["ticket_category_id"] = category.id if category else None
    save_config(cfg)
    target = channel or interaction.channel
    embed = discord.Embed(
        title="Support Tickets",
        description="Click **Open Ticket** below to create a private support channel and get the gamepass checkout link.",
        color=0xF8BBD0,
    )
    if isinstance(target, discord.TextChannel):
        await target.send(embed=embed, view=TicketPanelView())
    await interaction.response.send_message("Ticket system configured.", ephemeral=True)


@bot.tree.command(name="setup_gamepass", description="Set the Roblox gamepass link sent inside new tickets")
@app_commands.checks.has_permissions(administrator=True)
async def setup_gamepass(
    interaction: discord.Interaction,
    gamepass_url: str,
    price_label: str | None = None,
):
    url = gamepass_url.strip()
    if not url.startswith(("http://", "https://")):
        await interaction.response.send_message("Please provide a valid http/https gamepass URL.", ephemeral=True)
        return
    cfg = load_config()
    cfg["gamepass_url"] = url
    cfg["script_price_label"] = price_label.strip() if price_label else None
    save_config(cfg)
    msg = f"Gamepass checkout link set to {url}."
    if price_label:
        msg += f" Price label: **{price_label.strip()}**."
    await interaction.response.send_message(msg, ephemeral=True)


# --- Moderation Commands ---
@bot.tree.command(name="kick", description="Kick a member")
@app_commands.checks.has_permissions(kick_members=True)
async def kick(interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
    await member.kick(reason=reason)
    await interaction.response.send_message(f"Kicked {member} ({reason}).")
    if interaction.guild:
        await send_log(interaction.guild, "Kick", f"{member} kicked by {interaction.user.mention}: {reason}", 0xE57373)


@bot.tree.command(name="ban", description="Ban a member")
@app_commands.checks.has_permissions(ban_members=True)
async def ban(interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
    await member.ban(reason=reason)
    await interaction.response.send_message(f"Banned {member} ({reason}).")
    if interaction.guild:
        await send_log(interaction.guild, "Ban", f"{member} banned by {interaction.user.mention}: {reason}", 0xE57373)


@bot.tree.command(name="timeout", description="Timeout a member in minutes")
@app_commands.checks.has_permissions(moderate_members=True)
async def timeout(interaction: discord.Interaction, member: discord.Member, minutes: int, reason: str = "Timeout"):
    until = discord.utils.utcnow() + datetime.timedelta(minutes=minutes)
    await member.timeout(until, reason=reason)
    await interaction.response.send_message(f"Timed out {member} for {minutes}m ({reason}).")
    if interaction.guild:
        await send_log(interaction.guild, "Timeout", f"{member} muted for {minutes}m by {interaction.user.mention}.", 0xFFB74D)


@bot.tree.command(name="warn", description="Warn a member")
@app_commands.checks.has_permissions(moderate_members=True)
async def warn(interaction: discord.Interaction, member: discord.Member, reason: str):
    cfg = load_config()
    guild_warns = cfg.setdefault("warnings", {}).setdefault(str(member.id), [])
    guild_warns.append({"reason": reason, "by": interaction.user.id})
    save_config(cfg)
    await interaction.response.send_message(f"Warned {member.mention} (#{len(guild_warns)}): {reason}")
    if interaction.guild:
        await send_log(interaction.guild, "Warn", f"{member.mention} warned by {interaction.user.mention}: {reason}", 0xFFB74D)


@bot.tree.command(name="purge", description="Delete recent messages")
@app_commands.checks.has_permissions(manage_messages=True)
async def purge(interaction: discord.Interaction, amount: int):
    if not isinstance(interaction.channel, discord.TextChannel):
        return
    amount = max(1, min(amount, 100))
    deleted = await interaction.channel.purge(limit=amount)
    await interaction.response.send_message(f"Deleted {len(deleted)} messages.", ephemeral=True)


# --- Utility & Giveaway Commands ---
@bot.tree.command(name="say", description="Send an embed announcement")
@app_commands.checks.has_permissions(manage_messages=True)
async def say(interaction: discord.Interaction, title: str, message: str, channel: discord.TextChannel | None = None):
    target = channel or interaction.channel
    embed = discord.Embed(title=title, description=message, color=0xF8BBD0)
    if isinstance(target, discord.TextChannel):
        await target.send(embed=embed)
    await interaction.response.send_message("Announcement sent.", ephemeral=True)


@bot.tree.command(name="userinfo", description="Show info about a member")
async def userinfo(interaction: discord.Interaction, member: discord.Member | None = None):
    target = member or interaction.user
    embed = discord.Embed(title=str(target), color=0xF8BBD0)
    if isinstance(target, discord.Member):
        embed.set_thumbnail(url=target.display_avatar.url)
        embed.add_field(name="ID", value=str(target.id), inline=False)
        embed.add_field(name="Joined", value=discord.utils.format_dt(target.joined_at, "R") if target.joined_at else "Unknown")
        embed.add_field(name="Created", value=discord.utils.format_dt(target.created_at, "R"))
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="serverinfo", description="Show server stats")
async def serverinfo(interaction: discord.Interaction):
    guild = interaction.guild
    if not guild:
        return
    embed = discord.Embed(title=guild.name, color=0xF8BBD0)
    embed.add_field(name="Members", value=str(guild.member_count), inline=True)
    embed.add_field(name="Channels", value=str(len(guild.channels)), inline=True)
    embed.add_field(name="Roles", value=str(len(guild.roles)), inline=True)
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="giveaway_start", description="Start a button-based giveaway")
@app_commands.checks.has_permissions(manage_guild=True)
async def giveaway_start(interaction: discord.Interaction, prize: str, winners: int = 1):
    winners = max(1, min(winners, 20))
    embed = discord.Embed(
        title="Giveaway",
        description=f"Prize: **{prize}**\nWinners: **{winners}**\nClick **Enter Giveaway** to join.",
        color=0xF8BBD0,
    )
    await interaction.response.send_message("Giveaway started.", ephemeral=True)
    if isinstance(interaction.channel, discord.TextChannel):
        msg = await interaction.channel.send(embed=embed, view=GiveawayView(0))
        cfg = load_config()
        cfg.setdefault("giveaways", {})[str(msg.id)] = {
            "prize": prize,
            "winners": winners,
            "entries": [],
            "ended": False,
        }
        save_config(cfg)


@bot.tree.command(name="giveaway_end", description="Pick winners for a giveaway message")
@app_commands.checks.has_permissions(manage_guild=True)
async def giveaway_end(interaction: discord.Interaction, message_id: str):
    cfg = load_config()
    gw = cfg.get("giveaways", {}).get(message_id)
    if not gw:
        await interaction.response.send_message("Giveaway not found.", ephemeral=True)
        return
    entries = list(gw.get("entries", []))
    gw["ended"] = True
    save_config(cfg)
    if not entries:
        await interaction.response.send_message("Giveaway ended with no entries.")
        return
    count = min(int(gw.get("winners", 1)), len(entries))
    chosen = random.sample(entries, count)
    mentions = ", ".join(f"<@{uid}>" for uid in chosen)
    await interaction.response.send_message(f"Giveaway ended for **{gw['prize']}**. Winners: {mentions}")


def run_bot(token: str):
    bot.run(token)
