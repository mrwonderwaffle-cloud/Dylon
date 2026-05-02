import discord
from discord.ext import commands
import yt_dlp
import asyncio

TOKEN = "MTQ4OTk0ODQxNTYxNzE0MjgzNA.GJVhaI.nHMNUHC6gVfywa2bs28m08pk81IH3TbTq_Fa28"  # Replace with your bot token

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# Queue per guild
guild_queues = {}

# yt-dlp options
ytdl_opts = {
    'format': 'bestaudio/best',
    'quiet': True,
    'noplaylist': True
}
ytdl = yt_dlp.YoutubeDL(ytdl_opts)

# FFmpeg options with reconnect
ffmpeg_opts = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn'
}

# --------------------
# Helper functions
# --------------------
async def get_audio(search):
    loop = asyncio.get_event_loop()
    data = await loop.run_in_executor(
        None,
        lambda: ytdl.extract_info(f"ytsearch:{search}", download=False)
    )
    entry = data['entries'][0]

    # Get direct audio URL for FFmpeg
    formats = entry.get('formats', [entry])
    audio_url = None
    for f in formats:
        if f.get('acodec') != 'none' and f.get('vcodec') == 'none':
            audio_url = f['url']
            break
    if not audio_url:
        audio_url = entry['url']

    return audio_url, entry['title']

async def play_next(ctx):
    queue = guild_queues.get(ctx.guild.id, [])
    if queue:
        url, title = queue.pop(0)
        vc = ctx.voice_client
        vc.play(
            discord.FFmpegPCMAudio(url, **ffmpeg_opts),
            after=lambda e: asyncio.run_coroutine_threadsafe(play_next(ctx), bot.loop)
        )
        await ctx.send(f"🎶 Now playing: {title}")

# --------------------
# Events
# --------------------
@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user}")

@bot.event
async def on_command_error(ctx, error):
    print(f"❌ Error: {error}")
    await ctx.send(f"❌ Error: {error}")

# --------------------
# Commands
# --------------------
@bot.command()
async def join(ctx):
    if ctx.author.voice:
        await ctx.author.voice.channel.connect()
        await ctx.send("✅ Joined your voice channel!")
    else:
        await ctx.send("❌ You need to be in a voice channel first.")

@bot.command()
async def leave(ctx):
    if ctx.voice_client:
        await ctx.voice_client.disconnect()
        await ctx.send("👋 Left the voice channel!")
    else:
        await ctx.send("❌ I'm not in a voice channel.")

@bot.command()
async def play(ctx, *, search: str):
    if not ctx.author.voice:
        await ctx.send("❌ Join a voice channel first.")
        return

    # Join or move to voice channel
    channel = ctx.author.voice.channel
    if ctx.voice_client is None:
        await channel.connect()
    else:
        await ctx.voice_client.move_to(channel)

    url, title = await get_audio(search)
    queue = guild_queues.setdefault(ctx.guild.id, [])
    queue.append((url, title))
    await ctx.send(f"➕ Added to queue: {title}")

    # Play if not already playing
    if not ctx.voice_client.is_playing():
        await play_next(ctx)

@bot.command()
async def skip(ctx):
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.stop()
        await ctx.send("⏭️ Skipped")

@bot.command()
async def stop(ctx):
    if ctx.voice_client:
        guild_queues[ctx.guild.id] = []
        await ctx.voice_client.disconnect()
        await ctx.send("⏹️ Stopped and cleared queue")

@bot.command()
async def pause(ctx):
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.pause()
        await ctx.send("⏸️ Paused")

@bot.command()
async def resume(ctx):
    if ctx.voice_client and ctx.voice_client.is_paused():
        ctx.voice_client.resume()
        await ctx.send("▶️ Resumed")

@bot.command(name="queue")
async def queue_cmd(ctx):
    queue = guild_queues.get(ctx.guild.id, [])
    if not queue:
        await ctx.send("📭 Queue is empty")
    else:
        msg = "\n".join([f"{i+1}. {song[1]}" for i, song in enumerate(queue)])
        await ctx.send(f"📜 Queue:\n{msg}")

# --------------------
# Run the bot
# --------------------
bot.run(TOKEN)