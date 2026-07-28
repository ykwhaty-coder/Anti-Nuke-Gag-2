import discord
from discord import app_commands
import requests
import asyncio
import os
from flask import Flask
from threading import Thread

# REQUIRED ROLE NAME: Change this to the exact name of the role you want to allow
ALLOWED_ROLE_NAME = "Voucher" 

# Create a small background Flask web server to satisfy Render's free tier requirements
app = Flask('')

@app.route('/')
def home():
    return "Bot is alive!"

def run_web_server():
    app.run(host='0.0.0.0', port=10000)

def keep_alive():
    t = Thread(target=run_web_server)
    t.start()

class MyBot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)
        self.active_loops = {} 

    async def on_ready(self):
        await self.tree.sync()
        print(f"Logged in as {self.user} and Slash Commands synced globally!")

bot = MyBot()

def has_permission(interaction: discord.Interaction) -> bool:
    if interaction.user.guild_permissions.administrator:
        return True
    user_roles = [role.name for role in interaction.user.roles]
    if ALLOWED_ROLE_NAME in user_roles:
        return True
    return False

# 1. THE START COMMAND (/botauto)
@bot.tree.command(name="botauto", description="Starts a custom user-token automated message loop.")
@app_commands.describe(
    message="The text message you want to send",
    token="The personal Discord user account token to send the message",
    channel="The target Channel ID string",
    number="The loop interval delay in SECONDS"
)
async def botauto(interaction: discord.Interaction, message: str, token: str, channel: str, number: int):
    if not has_permission(interaction):
        await interaction.response.send_message(f"❌ You do not have permission to use this bot.", ephemeral=True)
        return

    if number < 1:
        await interaction.response.send_message("❌ Interval number must be at least 1 second.", ephemeral=True)
        return

    if channel in bot.active_loops:
        await interaction.response.send_message(f"⚠️ A background loop is already actively running in channel {channel}.", ephemeral=True)
        return

    await interaction.response.send_message(
        f"✅ Remote loop initialized! Your user profile will text channel {channel} every {number} seconds.", 
        ephemeral=True
    )
    
    url = f"https://discord.com{channel}/messages"
    headers = {
        "Authorization": token,
        "Content-Type": "application/json"
    }
    payload = {
        "content": message
    }

    async def loop_task():
        try:
            while True:
                loop = asyncio.get_event_loop()
                response = await loop.run_in_executor(
                    None, 
                    lambda: requests.post(url, json=payload, headers=headers)
                )
                
                if response.status_code == 200:
                    print(f"Successfully broadcasted to remote channel {channel}")
                else:
                    print(f"Request failed for remote channel {channel}: Status {response.status_code}")
                
                await asyncio.sleep(number)
        except asyncio.CancelledError:
            print(f"Background task cleanup: Loop for channel {channel} successfully destroyed.")

    task = bot.loop.create_task(loop_task())
    bot.active_loops[channel] = task

# 2. THE STOP COMMAND (/botautostop)
@bot.tree.command(name="botautostop", description="Stops an active automated loop running in a specific channel.")
@app_commands.describe(
    channel="The target Channel ID string of the loop you want to terminate"
)
async def botautostop(interaction: discord.Interaction, channel: str):
    if not has_permission(interaction):
        await interaction.response.send_message(f"❌ You do not have permission to use this bot.", ephemeral=True)
        return

    if channel in bot.active_loops:
        task = bot.active_loops.pop(channel)
        task.cancel()
        await interaction.response.send_message(f"🛑 Successfully terminated and cleared the remote loop running in channel {channel}!", ephemeral=True)
    else:
        await interaction.response.send_message(f"❌ No active automation loop found matching Channel ID: {channel}", ephemeral=True)

# Start the web server and connect the bot using your static token string
keep_alive()
BOT_TOKEN = "MTUzMTQ3ODc5MTc4MjkyNDM2OA.GvRHLx.RzPUPeGDe-4Mr6MpF5gimnCysPtPUK8Wcr-4vU"
bot.run(BOT_TOKEN)
