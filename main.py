import discord
from discord import app_commands
from discord.ui import View, Button
import db
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv

# --- Setup ---
intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)

drak = 'drak.html'

load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")

# --- Button View ---
class AddShotView(View):
    def __init__(self, user):
        super().__init__(timeout=30)
        self.user = user

    async def interaction_check(self, interaction: discord.Interaction):
        if interaction.user.id != self.user.id:
            await interaction.response.send_message(
                "🚫 You can’t use these buttons!", ephemeral=True
            )
            return False
        return True

    async def disable_all(self, interaction: discord.Interaction):
        for child in self.children:
            child.disabled = True
        await interaction.message.edit(view=self)

    @discord.ui.button(label="Normal", style=discord.ButtonStyle.secondary)
    async def normal(self, interaction: discord.Interaction, button: Button):
        db.add_shot(interaction.user.name, 1)
        await self.disable_all(interaction)
        await interaction.response.send_message("✅ Added **1 Normal shot!**", ephemeral=True)

    @discord.ui.button(label="Severo", style=discord.ButtonStyle.primary)
    async def severo(self, interaction: discord.Interaction, button: Button):
        db.add_shot(interaction.user.name, 3)
        await self.disable_all(interaction)
        await interaction.response.send_message("🔥 Added **3 Severo shots!**", ephemeral=True)

    @discord.ui.button(label="Xorume dos Infernos", style=discord.ButtonStyle.danger)
    async def xorume(self, interaction: discord.Interaction, button: Button):
        db.add_shot(interaction.user.name, 10)
        await self.disable_all(interaction)
        await interaction.response.send_message("💀 Added **10 Xorume dos Infernos shots!**", ephemeral=True)



# --- /add_shot Command ---
@tree.command(name="add_shot", description="Add a shot with selectable intensity.")
async def add_shot_command(interaction: discord.Interaction):
    view = AddShotView(interaction.user)
    await interaction.response.send_message(
        "Choose your poison:", view=view, ephemeral=False
    )


# --- /get_shots Command ---
@tree.command(name="get_shots", description="Fetch the last 10 shots or all shots for a given day.")
@app_commands.describe(date="Optional date in dd/mm/yyyy format")
async def get_shots_command(interaction: discord.Interaction, date: str = None):
    try:
        if date:
            # Convert dd/mm/yyyy to yyyy-mm-dd for db.py
            parsed_date = datetime.strptime(date, "%d/%m/%Y").strftime("%Y-%m-%d")
            shots = db.get_shots_by_day(parsed_date)
            title = f"📅 Shots for {date}"
        else:
            shots = db.get_last_shots(10)
            title = "🔟 Last 10 Shots"

        if not shots:
            await interaction.response.send_message("No shots found for that period.", ephemeral=True)
            return

        # Format shots
        lines = []
        for s in shots:
            shot_time = datetime.fromtimestamp(s[3]).strftime("%d/%m/%Y %H:%M")
            lines.append(f"**{s[1]}** — `{s[2]}` shots at *{shot_time}*")

        msg = f"**{title}**\n" + "\n".join(lines)
        await interaction.response.send_message(msg, ephemeral=False)

    except ValueError:
        await interaction.response.send_message("⚠️ Invalid date format. Use `dd/mm/yyyy`.", ephemeral=True)


# --- Contest Voting View ---
class ContestVoteView(View):
    def __init__(self, shot_id: int, required_votes: int = 3):
        super().__init__(timeout=60)
        self.shot_id = shot_id
        self.required_votes = required_votes
        self.yes_votes = 0
        self.voters = set()

    async def interaction_check(self, interaction: discord.Interaction):
        if interaction.user.name == drak:
            await interaction.response.send_message(
                "🚫 You are not allowed to vote on this shot.", ephemeral=True
            )
            return False

        if interaction.user.id in self.voters:
            await interaction.response.send_message("You already voted!", ephemeral=True)
            return False
        return True

    async def check_votes(self, interaction: discord.Interaction):
        if self.yes_votes >= self.required_votes:
            db.revert_shot(self.shot_id, "Community Vote")
            for child in self.children:
                child.disabled = True
            await interaction.message.edit(view=self)
            await interaction.followup.send(f"💀 Shot #{self.shot_id} has been reverted!", ephemeral=False)
            self.stop()

    @discord.ui.button(label="Yes, revert", style=discord.ButtonStyle.danger)
    async def yes(self, interaction: discord.Interaction, button: Button):
        self.yes_votes += 1
        self.voters.add(interaction.user.id)
        await interaction.response.send_message(f"You voted YES ({self.yes_votes}/{self.required_votes})", ephemeral=True)
        await self.check_votes(interaction)

    @discord.ui.button(label="No, keep", style=discord.ButtonStyle.secondary)
    async def no(self, interaction: discord.Interaction, button: Button):
        self.voters.add(interaction.user.id)
        await interaction.response.send_message("You voted NO.", ephemeral=True)


# --- /contest_shot Command ---
@tree.command(name="contest_shot", description="Contest a shot. If no ID is provided, contests the last shot.")
@app_commands.describe(shot_id="Optional shot ID")
async def contest_shot(interaction: discord.Interaction, shot_id: int = None):
    # Fetch the shot
    if shot_id is None:
        shots = db.get_last_shots(1)
        if not shots:
            await interaction.response.send_message("No shots found.", ephemeral=True)
            return
        shot = shots[0]
    else:
        shot = db.get_shot_by_id(shot_id)
        if not shot:
            await interaction.response.send_message(f"Shot #{shot_id} not found.", ephemeral=True)
            return

    shot_id = shot[0]
    timestamp = datetime.fromtimestamp(shot[3])
    contested = shot[4]

    if contested:
        await interaction.response.send_message("⚠️ This shot has already been contested.", ephemeral=True)
        return

    if datetime.utcnow() - timestamp > timedelta(days=1):
        await interaction.response.send_message("⚠️ Shots older than 1 day cannot be contested.", ephemeral=True)
        return

    db.mark_contested(shot_id)
    await interaction.response.send_message(f"Shot #{shot_id} is now contested! Voting to revert begins.", ephemeral=False)

    view = ContestVoteView(shot_id)
    await interaction.followup.send("Vote to revert the shot:", view=view, ephemeral=False)


# --- /drink_shot Command ---
@tree.command(name="drink_shot", description="Mark the last non-reverted shot as drank, with optional image.")
@app_commands.describe(image="Optional image URL of the drink")
async def drink_shot_command(interaction: discord.Interaction, image: str = None):
    # Fetch last non-reverted, non-drinked shot
    shot_to_drink = db.get_last_undrunk_shot()

    if not shot_to_drink:
        await interaction.response.send_message("No eligible shots found to drink!", ephemeral=True)
        return

    shot_id = shot_to_drink[0]
    db.mark_drinked(shot_id, interaction.user.name, image)

    shot_time = datetime.fromtimestamp(shot_to_drink[3]).strftime("%d/%m/%Y %H:%M")
    msg = f"🥂 {interaction.user.name} drank shot #{shot_id} by **{shot_to_drink[1]}** ({shot_to_drink[2]} value) taken at {shot_time}."

    if image:
        embed = discord.Embed(description=msg, color=discord.Color.green())
        embed.set_image(url=image)
        await interaction.response.send_message(embed=embed)
    else:
        await interaction.response.send_message(msg)


@tree.command(name="status", description="Show overall shot statistics 🍺")
async def status(interaction: discord.Interaction):
    total_value = db.sum_shot_values()
    total_shots = db.count_shots()
    reverted_count = db.count_reverted_shots()
    top_user, top_count = db.top_shooter()
    last_drink_image = db.get_last_drink_image()

    embed = discord.Embed(
        title="📊 Shot Status",
        color=discord.Color.gold(),
        timestamp=datetime.now()
    )
    embed.add_field(name="💰 Total Value", value=f"{total_value}", inline=True)
    embed.add_field(name="🎯 Active Shots", value=f"{total_shots}", inline=True)
    embed.add_field(name="🌀 Reverted Shots", value=f"{reverted_count}", inline=True)
    embed.add_field(name="🏆 Top Shooter", value=f"{top_user} ({top_count} shots)", inline=False)

    if last_drink_image:
        embed.set_image(url=last_drink_image)
        embed.set_footer(text="Last drink captured 🍻")
    else:
        embed.set_footer(text="No drink images yet 👀")

    await interaction.response.send_message(embed=embed)


@tree.command(name="my_stats", description="Show your personal shot statistics 🍹")
async def my_stats_command(interaction: discord.Interaction):
    user_name = interaction.user.name
    stats = db.my_stats(user_name)

    embed = discord.Embed(
        title=f"📊 {user_name}'s Stats",
        color=discord.Color.purple(),
        timestamp=datetime.now()
    )
    embed.add_field(name="🎯 Shots Added", value=stats["total_shots"], inline=True)
    embed.add_field(name="🔥 Active Shots", value=stats["active_shots"], inline=True)
    embed.add_field(name="💰 Total Value", value=stats["total_value"], inline=True)
    embed.add_field(name="🍻 Drinks Taken", value=stats["drink_count"], inline=True)

    if stats["last_drink_image"]:
        embed.set_image(url=stats["last_drink_image"])
        embed.set_footer(text="Last drink captured 🍸")
    else:
        embed.set_footer(text="No drink images yet 👀")

    await interaction.response.send_message(embed=embed)


# --- Ready Event ---
GUILD_ID = 785752997376426044  # replace with your server's ID

@client.event
async def on_ready():
    guild = discord.Object(id=GUILD_ID)
    tree.clear_commands(guild=guild)
    await tree.sync(guild=guild)
    print(f"✅ Logged in as {client.user} and commands synced to guild {GUILD_ID}")


# --- Run Bot ---
client.run(DISCORD_TOKEN)
