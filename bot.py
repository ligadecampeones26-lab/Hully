import discord
from discord import app_commands
from discord.ext import commands
import os
import json
from datetime import datetime
from zoneinfo import ZoneInfo
import re, io, urllib.request
from PIL import Image, ImageDraw, ImageFont

TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
intents.members = True
bot = commands.Bot(command_prefix="!", intents=intents)

# ========== HELPERS ==========
def hora_mty():
    ahora = datetime.now(ZoneInfo("America/Monterrey"))
    return ahora.strftime("%d/%m/%Y %H:%M")
def tiene_rol_clave(member):    
    claves = ["admin", "founder", "co owner", "co-owner", "coowner", "owner", "dueño", "dueno", "manager"]
    for rol in member.roles:
        nombre = rol.name.lower()
        if any(c in nombre for c in claves):
            return True
        limpio = "".join(c for c in nombre if c.isalpha())
        if limpio == "dt" or nombre.strip().endswith(" dt") or "・dt" in nombre or "• dt" in nombre:
            return True
    return False

def es_dueno_o_admin(interaction: discord.Interaction):
    if interaction.user.id == interaction.guild.owner_id:
        return True
    if interaction.user.guild_permissions.administrator:
        return True
    claves = ["admin", "co owner", "co-owner", "coowner", "owner", "dueño", "dueno"]
    for rol in interaction.user.roles:
        if any(c in rol.name.lower() for c in claves):
            return True
    return False

# ========== CLUBES ==========
CLUBS_ARCHIVO = "clubs.json"
def cargar():
    if not os.path.exists(CLUBS_ARCHIVO):
        return {}
    try:
        with open(CLUBS_ARCHIVO, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}

# ========== MERCADO ==========
MERCADO_ARCHIVO = "mercado.json"
def cargar_mercado():
    if not os.path.exists(MERCADO_ARCHIVO):
        return {"abierto": True}
    try:
        with open(MERCADO_ARCHIVO, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {"abierto": True}
def guardar_mercado(d):
    with open(MERCADO_ARCHIVO, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2)

def mercado_abierto():
    return cargar_mercado().get("abierto", True)

@bot.event
async def on_ready():
    print(f"HULLY conectado como {bot.user} - NOVA COMMUNITY")
    try:
        synced = await bot.tree.sync()
        print(f"Comandos: {len(synced)}")
    except Exception as e:
        print(e)

# ======================================================
# /FICHAJE
# ======================================================
MAX_PLANTILLA = 14

def get_rol_club_anterior(member: discord.Member, guild_id):
    data = cargar()
    clubes = data.get(str(guild_id), {}).get("clubes", [])
    nombres_clubes = [c["nombre"] for c in clubes]
    for rol in member.roles:
        if rol.name in nombres_clubes:
            return rol
    return None

class FichajeView(discord.ui.View):
    def __init__(self, jugador: discord.Member, equipo_rol: discord.Role, solicitante: discord.Member):
        super().__init__(timeout=86400)
        self.jugador = jugador
        self.equipo_rol = equipo_rol
        self.solicitante = solicitante
        self.ya_respondido = False

    @discord.ui.button(label="Aceptar", style=discord.ButtonStyle.success, emoji="✅")
    async def aceptar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.jugador.id:
            await interaction.response.send_message("Solo el jugador fichado puede aceptar ❌", ephemeral=True)
            return
        if self.ya_respondido:
            await interaction.response.send_message("Ya se respondió ❌", ephemeral=True)
            return
        self.ya_respondido = True
        plazas_antes = len(self.equipo_rol.members)
        if plazas_antes >= MAX_PLANTILLA:
            for child in self.children:
                child.disabled = True
            await interaction.response.edit_message(view=self)
            await interaction.followup.send(f"❌ {self.equipo_rol.mention} ya tiene {MAX_PLANTILLA}/{MAX_PLANTILLA} plazas, no se puede fichar.", ephemeral=False)
            return
        rol_anterior = get_rol_club_anterior(self.jugador, interaction.guild_id)
        sale_de = "Agente libre"
        if rol_anterior and rol_anterior.id != self.equipo_rol.id:
            sale_de = rol_anterior.mention
            try:
                await self.jugador.remove_roles(rol_anterior, reason="Fichaje Nova Community")
            except:
                pass
        elif rol_anterior and rol_anterior.id == self.equipo_rol.id:
            await interaction.response.send_message("Ya está en ese equipo ❌", ephemeral=True)
            self.ya_respondido = False
            return
        try:
            await self.jugador.add_roles(self.equipo_rol, reason="Fichaje Nova Community")
        except Exception as e:
            await interaction.response.send_message(f"Error al dar rol ❌ {e}", ephemeral=True)
            return
        plazas_despues = len(self.equipo_rol.members)
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(view=self)
        e = discord.Embed(title="✅ Fichaje confirmado", description=f"{self.jugador.mention} ficha por {self.equipo_rol.mention}", color=discord.Color.green())
        e.add_field(name="Sale de", value=sale_de, inline=False)
        e.add_field(name="Llega a", value=self.equipo_rol.mention, inline=False)
        e.add_field(name="Mercado", value="Abierto ✅", inline=False)
        e.add_field(name="Aviso", value=f"{self.equipo_rol.mention} tiene {plazas_despues}/{MAX_PLANTILLA}\nplazas ocupadas.", inline=False)
        e.set_footer(text=f"NOVA COMMUNITY | Mercado | {hora_mty()}")
        if self.jugador.display_avatar:
            e.set_thumbnail(url=self.jugador.display_avatar.url)
        await interaction.followup.send(embed=e)

    @discord.ui.button(label="Rechazar", style=discord.ButtonStyle.danger, emoji="❌")
    async def rechazar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.jugador.id:
            await interaction.response.send_message("Solo el jugador fichado puede rechazar ❌", ephemeral=True)
            return
        if self.ya_respondido:
            await interaction.response.send_message("Ya se respondió ❌", ephemeral=True)
            return
        self.ya_respondido = True
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(view=self)
        e = discord.Embed(title="❌ Fichaje rechazado", description=f"{self.jugador.mention} rechazó fichar por {self.equipo_rol.mention}", color=discord.Color.red())
        e.set_footer(text=f"NOVA COMMUNITY | Mercado | {hora_mty()}")
        await interaction.followup.send(embed=e)

@bot.tree.command(name="fichaje", description="Proponer fichaje a un jugador")
@app_commands.describe(jugador="¿A quién quieres fichar?", equipo="¿Para qué equipo? @rol del equipo")
async def fichaje(interaction: discord.Interaction, jugador: discord.Member, equipo: discord.Role):
    if not es_dueno_o_admin(interaction) and not tiene_rol_clave(interaction.user) and equipo not in interaction.user.roles:
        await interaction.response.send_message("Solo Dueño, ADMIN o alguien del equipo puede fichar ❌", ephemeral=True)
        return
    if not mercado_abierto() and not es_dueno_o_admin(interaction):
        await interaction.response.send_message("🔒 Mercado cerrado. Los DT con rol Manager no pueden usar este comando hasta que se reabra. ❌", ephemeral=True)
        return
    if jugador.bot:
        await interaction.response.send_message("No puedes fichar a un bot ❌", ephemeral=True)
        return
    if equipo in jugador.roles:
        await interaction.response.send_message("Ese jugador ya está en ese equipo ❌", ephemeral=True)
        return
    if len(equipo.members) >= MAX_PLANTILLA:
        await interaction.response.send_message(f"{equipo.mention} ya está lleno {MAX_PLANTILLA}/{MAX_PLANTILLA} ❌", ephemeral=True)
        return
    e = discord.Embed(title="Solicitud de fichaje", description=f"{jugador.mention}, {interaction.user.mention} te propone jugar en {equipo.mention}.\n\nAcepta o rechaza con los botones.", color=discord.Color.green())
    e.add_field(name="Equipo", value=equipo.mention, inline=False)
    e.set_footer(text=f"NOVA COMMUNITY | Mercado | {hora_mty()}")
    view = FichajeView(jugador, equipo, interaction.user)
    await interaction.response.send_message(embed=e, view=view)

# ======================================================
# /DESFICHAJE
# ======================================================
@bot.tree.command(name="desfichaje", description="Desfichar a un jugador de un equipo")
@app_commands.describe(jugador="¿A quién quieres desfichar?", equipo="¿De qué equipo? @rol del equipo")
async def desfichaje(interaction: discord.Interaction, jugador: discord.Member, equipo: discord.Role):
    if not es_dueno_o_admin(interaction) and not tiene_rol_clave(interaction.user) and equipo not in interaction.user.roles:
        await interaction.response.send_message("Solo Dueño, ADMIN o alguien del equipo puede desfichar ❌", ephemeral=True)
        return
    if not mercado_abierto() and not es_dueno_o_admin(interaction):
        await interaction.response.send_message("🔒 Mercado cerrado. Los DT con rol Manager no pueden usar este comando hasta que se reabra. ❌", ephemeral=True)
        return
    if equipo not in jugador.roles:
        await interaction.response.send_message(f"{jugador.mention} no está en {equipo.mention} ❌", ephemeral=True)
        return
    try:
        await jugador.remove_roles(equipo, reason="Desfichaje Nova Community")
    except Exception as e:
        await interaction.response.send_message(f"Error al quitar rol ❌ {e}\nRecuerda que el rol Hully debe estar por encima del rol del equipo.", ephemeral=True)
        return
    e = discord.Embed(title="🚨 Desfichaje", description=f"{jugador.mention} fue desfichado de {equipo.mention}.", color=discord.Color.red())
    e.add_field(name="Desfichado por", value=interaction.user.mention, inline=False)
    e.add_field(name="Ahora es agente libre.", value=" ", inline=False)
    e.add_field(name="Jugador", value=jugador.mention, inline=False)
    e.add_field(name="Equipo", value=equipo.mention, inline=False)
    e.set_footer(text=f"NOVA COMMUNITY | Desfichaje | {hora_mty()}")
    if jugador.display_avatar:
        e.set_thumbnail(url=jugador.display_avatar.url)
    await interaction.response.send_message(embed=e)

# ======================================================
# /DAR-SUB-DT
# ======================================================
class SubDTView(discord.ui.View):
    def __init__(self, jugador: discord.Member, equipo_rol: discord.Role):
        super().__init__(timeout=86400)
        self.jugador = jugador
        self.equipo_rol = equipo_rol
        self.ya_respondido = False

    def get_manager_rol(self, guild):
        for rol in guild.roles:
            if "manager" in rol.name.lower():
                return rol
        return None

    @discord.ui.button(label="Aceptar", style=discord.ButtonStyle.success, emoji="✅")
    async def aceptar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.jugador.id:
            await interaction.response.send_message("Solo el jugador puede aceptar ❌", ephemeral=True)
            return
        if self.ya_respondido:
            await interaction.response.send_message("Ya se respondió ❌", ephemeral=True)
            return
        self.ya_respondido = True
        manager_rol = self.get_manager_rol(interaction.guild)
        if not manager_rol:
            await interaction.response.send_message("No encontré el rol Manager ❌", ephemeral=True)
            return
        try:
            await self.jugador.add_roles(manager_rol, self.equipo_rol, reason="Sub-DT Nova Community")
        except Exception as e:
            await interaction.response.send_message(f"Error al dar roles ❌ {e}", ephemeral=True)
            return
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(view=self)
        e = discord.Embed(title="✅ Sub-DT confirmado", description=f"{self.jugador.mention} aceptó ser Sub-DT de {self.equipo_rol.mention}", color=discord.Color.gold())
        e.add_field(name="Jugador", value=self.jugador.mention, inline=False)
        e.add_field(name="Equipo", value=self.equipo_rol.mention, inline=False)
        e.add_field(name="Rol dado", value=manager_rol.mention, inline=False)
        e.set_footer(text=f"NOVA COMMUNITY | Staff | {hora_mty()}")
        if self.jugador.display_avatar:
            e.set_thumbnail(url=self.jugador.display_avatar.url)
        await interaction.followup.send(embed=e)

    @discord.ui.button(label="Rechazar", style=discord.ButtonStyle.danger, emoji="❌")
    async def rechazar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.jugador.id:
            await interaction.response.send_message("Solo el jugador puede rechazar ❌", ephemeral=True)
            return
        if self.ya_respondido:
            await interaction.response.send_message("Ya se respondió ❌", ephemeral=True)
            return
        self.ya_respondido = True
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(view=self)
        e = discord.Embed(title="❌ Solicitud de Sub-DT rechazada", description=f"{self.jugador.mention} rechazó ser Sub-DT de {self.equipo_rol.mention}", color=discord.Color.red())
        e.set_footer(text=f"NOVA COMMUNITY | Staff | {hora_mty()}")
        await interaction.followup.send(embed=e)

@bot.tree.command(name="dar-sub-dt", description="Dar Sub-DT a un jugador")
@app_commands.describe(jugador="¿A quién quieres dar Sub-DT?", equipo="¿Para qué equipo? @rol del equipo")
async def dar_sub_dt(interaction: discord.Interaction, jugador: discord.Member, equipo: discord.Role):
    if not es_dueno_o_admin(interaction) and not tiene_rol_clave(interaction.user) and equipo not in interaction.user.roles:
        await interaction.response.send_message("Solo Dueño, ADMIN o alguien del equipo puede dar Sub-DT ❌", ephemeral=True)
        return
    if not mercado_abierto() and not es_dueno_o_admin(interaction):
        await interaction.response.send_message("🔒 Mercado cerrado. Los DT con rol Manager no pueden usar este comando hasta que se reabra. ❌", ephemeral=True)
        return
    if jugador.bot:
        await interaction.response.send_message("No puedes dar Sub-DT a un bot ❌", ephemeral=True)
        return
    manager_rol = None
    for rol in interaction.guild.roles:
        if "manager" in rol.name.lower():
            manager_rol = rol
            break
    manager_text = manager_rol.mention if manager_rol else "Manager"
    e = discord.Embed(title="Solicitud de Sub-DT", description=f"{jugador.mention}, {interaction.user.mention} te propone ser Sub-DT de {equipo.mention}.\n\nAcepta o rechaza con los botones.", color=discord.Color.gold())
    e.add_field(name="Equipo", value=equipo.mention, inline=False)
    e.add_field(name="Rol que recibirás", value=manager_text, inline=False)
    e.set_footer(text=f"NOVA COMMUNITY | Staff | {hora_mty()}")
    view = SubDTView(jugador, equipo)
    await interaction.response.send_message(embed=e, view=view)

# ======================================================
# /MERCADO-CERRADO / /MERCADO-ABIERTO
# ======================================================
@bot.tree.command(name="mercado-cerrado", description="Cerrar el mercado de fichajes")
async def mercado_cerrado(interaction: discord.Interaction):
    if not es_dueno_o_admin(interaction):
        await interaction.response.send_message("Solo Dueño y ADMIN ❌", ephemeral=True)
        return
    guardar_mercado({"abierto": False})
    e = discord.Embed(title="🔒 Mercado cerrado", description="Se cerró el mercado de fichajes. Hasta que reabra no se pueden pedir fichajes ni nacionalizaciones. La organización avisará cuando vuelva a abrir.", color=discord.Color.red())
    e.set_footer(text=f"NOVA COMMUNITY | Mercado | {hora_mty()}")
    await interaction.response.send_message(content="@everyone", embed=e)

@bot.tree.command(name="mercado-abierto", description="Abrir el mercado de fichajes")
async def mercado_abierto_cmd(interaction: discord.Interaction):
    if not es_dueno_o_admin(interaction):
        await interaction.response.send_message("Solo Dueño y ADMIN ❌", ephemeral=True)
        return
    guardar_mercado({"abierto": True})
    e = discord.Embed(title="✅ Mercado abierto", description="Se abrió el mercado de fichajes. Ya se pueden pedir fichajes y nacionalizaciones. Los DT con rol Manager ya pueden usar /fichaje, /desfichaje y /dar-sub-dt.", color=discord.Color.green())
    e.set_footer(text=f"NOVA COMMUNITY | Mercado | {hora_mty()}")
    await interaction.response.send_message(content="@everyone", embed=e)
# ======================================================
# TOPS - NOVA LEAGUE
# ======================================================
import re
STATS_ARCHIVO = "stats.json"
def cargar_stats():
    if not os.path.exists(STATS_ARCHIVO):
        return {}
    try:
        with open(STATS_ARCHIVO, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}
def guardar_stats(d):
    with open(STATS_ARCHIVO, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)

def emoji_equipo(guild, nombre):
    # Busca al miembro por nombre escrito
    miembro = None
    for m in guild.members:
        if nombre.lower() in [m.name.lower(), m.display_name.lower()]:
            miembro = m
            break
    if not miembro:
        for m in guild.members:
            if nombre.lower() in m.display_name.lower() or nombre.lower() in m.name.lower():
                miembro = m
                break
    if not miembro:
        return "⚽"
    # Revisa sus roles de arriba a abajo, saltando ADMIN/Manager/@everyone
    for rol in reversed(miembro.roles):
        if rol.name == "@everyone" or "admin" in rol.name.lower() or "manager" in rol.name.lower():
            continue
        # 1. Emoji pegado al inicio del nombre del rol, ej: 🔴 Liverpool
        match = re.match(r"^([^\w\s]+)\s*", rol.name)
        if match and any(ord(c) > 8000 for c in match.group(1)):
            return match.group(1).strip()
        # 2. Emoji del server con nombre parecido al rol o al canal del equipo
        limpio = re.sub(r"[^a-z0-9]", "", rol.name.lower())
        for emoji in guild.emojis:
            if re.sub(r"[^a-z0-9]", "", emoji.name.lower()) in limpio or limpio in re.sub(r"[^a-z0-9]", "", emoji.name.lower()):
                return str(emoji)
        for canal in guild.channels:
            if limpio and limpio in re.sub(r"[^a-z0-9]", "", canal.name.lower()):
                match2 = re.match(r"^([^\w\s]+)", canal.name)
                if match2 and any(ord(c) > 8000 for c in match2.group(1)):
                    return match2.group(1).strip()
    return "⚽"

TOPS_INFO = {
    "goles": ("⚽ Top Goles", "goles"),
    "asistencias": ("🎯 Top Asistencias", "asistencias"),
    "tackles": ("🛡️ Top Tackles", "tackles"),
    "puntos": ("⭐ Top Puntos", "puntos"),
    "saves": ("🧤 Top Saves", "saves"),
}
MEDALLAS = ["🥇","🥈","🥉","4️⃣","5️⃣","6️⃣","7️⃣","8️⃣","9️⃣","🔟"]

def embed_top(guild, tipo):
    titulo, etiqueta = TOPS_INFO[tipo]
    data = cargar_stats().get(str(guild.id), {}).get("jugadores", {})
    lista = sorted(data.values(), key=lambda j: j.get(tipo, 0), reverse=True)
    lista = [j for j in lista if j.get(tipo, 0) > 0][:10]
    lineas = []
    for i, j in enumerate(lista):
        lineas.append(f"{MEDALLAS[i]} {j.get('emoji','⚽')} **{j['nombre']}** | {j.get(tipo,0)} {etiqueta}")
    if not lineas:
        lineas = ["Todavía no hay stats registradas."]
    e = discord.Embed(title=titulo, description="**Nova League**\n\n" + "\n".join(lineas), color=discord.Color.green())
    e.set_footer(text=f"NOVA COMMUNITY | Tops | {hora_mty()}")
    return e

async def actualizar_tops(guild):
    data = cargar_stats()
    mensajes = data.get(str(guild.id), {}).get("mensajes", {})
    for tipo, info in mensajes.items():
        try:
            canal = guild.get_channel(info["canal_id"])
            if canal:
                msg = await canal.fetch_message(info["mensaje_id"])
                await msg.edit(embed=embed_top(guild, tipo))
        except:
            pass

async def mandar_top(interaction, tipo):
    await interaction.response.send_message(embed=embed_top(interaction.guild, tipo))
    msg = await interaction.original_response()
    data = cargar_stats()
    servidor = data.setdefault(str(interaction.guild.id), {"jugadores": {}, "mensajes": {}})
    servidor.setdefault("mensajes", {})[tipo] = {"canal_id": interaction.channel.id, "mensaje_id": msg.id}
    guardar_stats(data)

@bot.tree.command(name="top-goles", description="Top goles Nova League")
async def top_goles(interaction: discord.Interaction):
    await mandar_top(interaction, "goles")

@bot.tree.command(name="top-asistencias", description="Top asistencias Nova League")
async def top_asistencias(interaction: discord.Interaction):
    await mandar_top(interaction, "asistencias")

@bot.tree.command(name="top-tackles", description="Top tackles Nova League")
async def top_tackles(interaction: discord.Interaction):
    await mandar_top(interaction, "tackles")

@bot.tree.command(name="top-puntos", description="Top puntos Nova League")
async def top_puntos(interaction: discord.Interaction):
    await mandar_top(interaction, "puntos")

@bot.tree.command(name="top-saves", description="Top saves Nova League")
async def top_saves(interaction: discord.Interaction):
    await mandar_top(interaction, "saves")

@bot.tree.command(name="registrar-stats", description="Registrar stats de un jugador, se suman")
@app_commands.describe(nombre="Nombre del jugador, escrito por ti", goles="Goles a sumar", asistencias="Asistencias a sumar", tackles="Tackles a sumar", saves="Saves a sumar", puntos="Puntos a sumar")
async def registrar_stats(interaction: discord.Interaction, nombre: str, goles: int = 0, asistencias: int = 0, tackles: int = 0, saves: int = 0, puntos: int = 0):
    if not es_dueno_o_admin(interaction):
        await interaction.response.send_message("Solo Dueño y ADMIN ❌", ephemeral=True)
        return
    data = cargar_stats()
    servidor = data.setdefault(str(interaction.guild.id), {"jugadores": {}, "mensajes": {}})
    jugadores = servidor.setdefault("jugadores", {})
    clave = nombre.lower()
    if clave not in jugadores:
        jugadores[clave] = {"nombre": nombre, "goles": 0, "asistencias": 0, "tackles": 0, "saves": 0, "puntos": 0, "emoji": "⚽"}
    j = jugadores[clave]
    j["nombre"] = nombre
    j["goles"] += goles
    j["asistencias"] += asistencias
    j["tackles"] += tackles
    j["saves"] += saves
    j["puntos"] += puntos
    j["emoji"] = emoji_equipo(interaction.guild, nombre)
    guardar_stats(data)
    await actualizar_tops(interaction.guild)
    e = discord.Embed(title="✅ Stats registradas", description=f"{j['emoji']} **{nombre}** | {j['goles']} goles | {j['asistencias']} asistencias | {j['tackles']} tackles | {j['saves']} saves | {j['puntos']} puntos", color=discord.Color.green())
    e.set_footer(text=f"NOVA COMMUNITY | Tops | {hora_mty()}")
    await interaction.response.send_message(embed=e, ephemeral=True)

@bot.tree.command(name="reiniciar-tops", description="Borrar todas las stats de los tops")
async def reiniciar_tops(interaction: discord.Interaction):
    if not es_dueno_o_admin(interaction):
        await interaction.response.send_message("Solo Dueño y ADMIN ❌", ephemeral=True)
        return
    data = cargar_stats()
    mensajes = data.get(str(interaction.guild.id), {}).get("mensajes", {})
    data[str(interaction.guild.id)] = {"jugadores": {}, "mensajes": mensajes}
    guardar_stats(data)
    await actualizar_tops(interaction.guild)
    await interaction.response.send_message("🗑️ Tops reiniciados, se borraron todas las stats ✅", ephemeral=True)

# ======================================================
# /MECANICA-BALON-DE-ORO
# ======================================================
@bot.tree.command(name="mecanica-balon-de-oro", description="Mecánica Balón de Oro")
async def mecanica_balon_de_oro(interaction: discord.Interaction):
    texto = """**Sistema de puntos**
Así se ganan los puntos para el Balón de Oro:

🏆 **Tops**
**1er lugar** de un top = **10 puntos**
**2do lugar** = **7 puntos**
**3er lugar** = **5 puntos**

Osea, entre más tops lideres, más puntos sumas.

⭐ **MVP del partido**
Ser el MVP del partido = **5 puntos**

🔥 **Mejor jugador de una final**
Ser el mejor jugador de una final = **5 puntos**

🏆 **Títulos**
Ganar la **Liga** = **10 puntos**
Ganar la **Champions** = **10 puntos**

🗳️ **Ganador de la votación**
Ganar la votación = **20 puntos**

📋 **Nominados**
Se anuncian los **10 nominados** al Balón de Oro.

Después se revela el **Top 5**, luego el **4, 3, 2** y al final **el ganador**."""
    e = discord.Embed(title="⭐ Mecánica Balón de Oro", description=texto, color=discord.Color.purple())
    e.set_footer(text=f"NOVA COMMUNITY | Balón de Oro | {hora_mty()}")
    await interaction.response.send_message(embed=e)
# ======================================================
# /FINALIZAR-TOPS
# ======================================================
PREMIOS_TOPS = {
    "goles": ("Golden Boy", "máximo goleador", "goles", "🔥"),
    "asistencias": ("Playmaker", "máximo asistidor", "asistencias", "🎯"),
    "tackles": ("Top Tackler", "máximo en tackles", "tackles", "🛡️"),
    "saves": ("Guante de Oro", "máximo en saves", "saves", "🧤"),
}

def buscar_miembro(guild, nombre):
    for m in guild.members:
        if nombre.lower() in [m.name.lower(), m.display_name.lower()]:
            return m
    for m in guild.members:
        if nombre.lower() in m.display_name.lower() or nombre.lower() in m.name.lower():
            return m
    return None

@bot.tree.command(name="finalizar-tops", description="Finalizar tops, dar roles de premio y anunciar ganadores")
async def finalizar_tops(interaction: discord.Interaction):
    if not es_dueno_o_admin(interaction):
        await interaction.response.send_message("Solo Dueño, Co Owner y ADMIN ❌", ephemeral=True)
        return
    await interaction.response.defer()

    # Detecta la season del nombre del server: S1, S2, S3...
    match = re.search(r"\bS(\d+)\b", interaction.guild.name, re.IGNORECASE)
    season = f"S{match.group(1)}" if match else "S1"

    data = cargar_stats().get(str(interaction.guild.id), {}).get("jugadores", {})
    if not data:
        await interaction.followup.send("No hay stats registradas ❌", ephemeral=True)
        return

    for tipo, (premio, descripcion, etiqueta, emoji) in PREMIOS_TOPS.items():
        lista = sorted(data.values(), key=lambda j: j.get(tipo, 0), reverse=True)
        lista = [j for j in lista if j.get(tipo, 0) > 0]
        if not lista:
            continue
        ganador = lista[0]
        miembro = buscar_miembro(interaction.guild, ganador["nombre"])
        mencion = miembro.mention if miembro else f"**{ganador['nombre']}**"

        # Crea el rol si no existe, ej: S1・Golden Boy
        nombre_rol = f"{season}・{premio}"
        rol = discord.utils.get(interaction.guild.roles, name=nombre_rol)
        if not rol:
            try:
                rol = await interaction.guild.create_role(name=nombre_rol, color=discord.Color.gold(), reason=f"Premio {premio} {season} Nova League")
            except Exception as e:
                await interaction.followup.send(f"No pude crear el rol {nombre_rol} ❌ {e}\nRevisa que Hully tenga Manage Roles y esté arriba.", ephemeral=True)
                continue
        if miembro:
            try:
                await miembro.add_roles(rol, reason=f"Premio {premio} {season}")
            except:
                pass

        siguen = ""
        if len(lista) > 1:
            partes = [f"{j['nombre']} ({j.get(tipo,0)})" for j in lista[1:3]]
            siguen = f"\nLe siguen {' y '.join(partes)}."

        mensaje = (
            f"## {emoji} {premio} · Nova League {season}\n"
            f"{mencion} es el **{descripcion}** de la Nova League {season} con **{ganador.get(tipo,0)} {etiqueta}**. "
            f"Se lleva el rol **{rol.mention}** {emoji}"
            f"{siguen}"
        )
        await interaction.followup.send(mensaje)

    await interaction.followup.send(f"✅ Tops finalizados {season}. Ya se crearon los roles y se anunciaron los ganadores.")
# ======================================================
# /INSCRIPCION-CLUBES y /LISTA
# ======================================================
import io
from PIL import Image

def guardar_clubes(d):
    with open(CLUBS_ARCHIVO, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)

def embed_inscripcion(guild):
    data = cargar()
    clubes = data.get(str(guild.id), {}).get("clubes", [])
    e = discord.Embed(title="Inscribir Club", description=f"Presiona el boton de abajo y sigue las instrucciones para registrar tu club en Nova League.\n\nClubes inscritos: {len(clubes)}/12", color=discord.Color.purple())
    e.set_footer(text=f"NOVA COMMUNITY | Inscripción | {hora_mty()}")
    return e

async def actualizar_inscripcion(guild):
    data = cargar()
    info = data.get(str(guild.id), {}).get("inscripcion")
    if not info:
        return
    try:
        canal = guild.get_channel(info["canal_id"])
        msg = await canal.fetch_message(info["mensaje_id"])
        await msg.edit(embed=embed_inscripcion(guild), view=InscribirClubView())
    except:
        pass

def procesar_escudo(datos):
    from collections import deque
    img = Image.open(io.BytesIO(datos)).convert("RGBA")
    # Si ya trae fondo transparente, se deja así
    if img.getextrema()[3][0] < 250:
        salida = io.BytesIO()
        img.save(salida, format="PNG")
        salida.seek(0)
        return salida, img
    # Solo quita el fondo conectado a las orillas, no el de adentro del escudo
    ancho, alto = img.size
    pixeles = img.load()
    fondo = img.getpixel((0, 0))[:3]
    visitados = set()
    cola = deque()
    for x in range(ancho):
        cola.append((x, 0)); cola.append((x, alto - 1))
    for y in range(alto):
        cola.append((0, y)); cola.append((ancho - 1, y))
    while cola:
        x, y = cola.popleft()
        if (x, y) in visitados or x < 0 or y < 0 or x >= ancho or y >= alto:
            continue
        visitados.add((x, y))
        r, g, b, a = pixeles[x, y]
        if abs(r-fondo[0]) < 40 and abs(g-fondo[1]) < 40 and abs(b-fondo[2]) < 40:
            pixeles[x, y] = (r, g, b, 0)
            cola.extend([(x+1, y), (x-1, y), (x, y+1), (x, y-1)])
    # Recorta lo transparente que sobra
    caja = img.getbbox()
    if caja:
        img = img.crop(caja)
    salida = io.BytesIO()
    img.save(salida, format="PNG")
    salida.seek(0)
    return salida, img

def color_dominante(img):
    chica = img.resize((50, 50))
    colores = {}
    for r, g, b, a in chica.getdata():
        if a < 128 or (r > 240 and g > 240 and b > 240) or (r < 15 and g < 15 and b < 15):
            continue
        clave = (r//32*32, g//32*32, b//32*32)
        colores[clave] = colores.get(clave, 0) + 1
    if not colores:
        return discord.Color.purple()
    r, g, b = max(colores, key=colores.get)
    return discord.Color.from_rgb(r, g, b)

class NombreClubModal(discord.ui.Modal, title="Inscribir Club"):
    nombre = discord.ui.TextInput(label="Nombre del club", placeholder="Ej: Barcelona", max_length=50)
    async def on_submit(self, interaction: discord.Interaction):
        nombre_club = str(self.nombre).strip()
        data = cargar()
        clubes = data.get(str(interaction.guild.id), {}).get("clubes", [])
        if len(clubes) >= 12:
            await interaction.response.send_message("Ya están los 12/12 clubes ❌", ephemeral=True)
            return
        if any(c["nombre"].lower() == nombre_club.lower() for c in clubes):
            await interaction.response.send_message("Ese club ya está inscrito ❌", ephemeral=True)
            return
        await interaction.response.send_message(f"📸 **{nombre_club}**, ahora manda tu foto del escudo en este mismo chat. Tienes 2 minutos.", ephemeral=True)

        def check(m):
            return m.author.id == interaction.user.id and m.channel.id == interaction.channel.id and len(m.attachments) > 0
        try:
            mensaje = await bot.wait_for("message", check=check, timeout=120)
        except:
            await interaction.followup.send("Se acabó el tiempo, vuelve a picarle al botón ❌", ephemeral=True)
            return

        datos = await mensaje.attachments[0].read()
        try:
            escudo_png, img = procesar_escudo(datos)
        except:
            await interaction.followup.send("Esa imagen no la pude leer, manda un PNG o JPG ❌", ephemeral=True)
            return

        # Crea rol del equipo con color del escudo
        rol_equipo = discord.utils.get(interaction.guild.roles, name=nombre_club)
        if not rol_equipo:
            rol_equipo = await interaction.guild.create_role(name=nombre_club, color=color_dominante(img), mentionable=True, reason="Club inscrito Nova League")
        # Rol Manager exacto como el de tu foto
        rol_manager = discord.utils.get(interaction.guild.roles, name="Manager")
        roles_dar = [rol_equipo] + ([rol_manager] if rol_manager else [])
        await interaction.user.add_roles(*roles_dar, reason="DT club inscrito")

                # Crea el emoji del equipo con el escudo sin fondo
        emoji_equipo = None
        try:
            img_emoji = img.copy()
            img_emoji.thumbnail((128, 128))
            buffer_emoji = io.BytesIO()
            img_emoji.save(buffer_emoji, format="PNG")
            nombre_emoji = re.sub(r"[^a-zA-Z0-9_]", "_", nombre_club)[:32]
            emoji_equipo = await interaction.guild.create_custom_emoji(name=nombre_emoji, image=buffer_emoji.getvalue(), reason="Escudo club Nova League")
        except Exception as e:
            print(f"No pude crear emoji: {e}")

        data = cargar()
        servidor = data.setdefault(str(interaction.guild.id), {"clubes": []})
        servidor.setdefault("clubes", []).append({"nombre": nombre_club, "rol_id": rol_equipo.id, "dt_id": interaction.user.id, "emoji": str(emoji_equipo) if emoji_equipo else ""})
        guardar_clubes(data)
        await actualizar_inscripcion(interaction.guild)

        e = discord.Embed(title="✅ Club inscrito", description=f"{emoji_equipo or ''} **{nombre_club}** {rol_equipo.mention}\nDT: {interaction.user.mention}", color=discord.Color.purple())
        e.set_image(url="attachment://escudo.png")
        e.set_footer(text=f"NOVA COMMUNITY | Inscripción | {hora_mty()}")
        await interaction.channel.send(embed=e, file=discord.File(escudo_png, filename="escudo.png"))

class InscribirClubView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
    @discord.ui.button(label="Inscribir Club", style=discord.ButtonStyle.success, custom_id="inscribir_club")
    async def inscribir(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(NombreClubModal())

@bot.tree.command(name="inscripcion-clubes", description="Abrir inscripción de clubes Nova League")
async def inscripcion_clubes(interaction: discord.Interaction):
    if not es_dueno_o_admin(interaction):
        await interaction.response.send_message("Solo Dueño, Founder y Admin ❌", ephemeral=True)
        return
    await interaction.response.send_message(embed=embed_inscripcion(interaction.guild), view=InscribirClubView())
    msg = await interaction.original_response()
    data = cargar()
    servidor = data.setdefault(str(interaction.guild.id), {"clubes": []})
    servidor["inscripcion"] = {"canal_id": interaction.channel.id, "mensaje_id": msg.id}
    guardar_clubes(data)

@bot.tree.command(name="lista", description="Lista de clubes inscritos y sus DT")
async def lista(interaction: discord.Interaction):
    data = cargar()
    clubes = data.get(str(interaction.guild.id), {}).get("clubes", [])
    rol_manager = discord.utils.get(interaction.guild.roles, name="Manager")
    lineas = []
    for i, club in enumerate(clubes, start=1):
        rol = interaction.guild.get_role(club.get("rol_id", 0))
        if not rol:
            rol = discord.utils.get(interaction.guild.roles, name=club["nombre"])
        mencion_rol = rol.mention if rol else f"**{club['nombre']}**"
        # DT = los del rol del equipo que también tengan Manager
        dts = []
        if rol and rol_manager:
            dts = [m.mention for m in rol.members if rol_manager in m.roles]
        texto_dt = ", ".join(dts) if dts else "Sin DT"
        lineas.append(f"**{i}.** {mencion_rol}\nDT: {texto_dt}")
    if not lineas:
        lineas = ["Todavía no hay clubes inscritos."]
    e = discord.Embed(title="📋 Clubes inscritos", description="\n\n".join(lineas), color=discord.Color.purple())
    e.set_footer(text=f"NOVA COMMUNITY | Nova League | {hora_mty()}")
    await interaction.response.send_message(embed=e)
@bot.tree.command(name="reiniciar-lista", description="Reiniciar la lista de clubes desde 0")
async def reiniciar_lista(interaction: discord.Interaction):
    if not es_dueno_o_admin(interaction):
        await interaction.response.send_message("Solo Dueño, Founder y Admin ❌", ephemeral=True)
        return
    data = cargar()
    servidor = data.setdefault(str(interaction.guild.id), {"clubes": []})
    servidor["clubes"] = []
    guardar_clubes(data)
    await actualizar_inscripcion(interaction.guild)
    await interaction.response.send_message("🗑️ Lista reiniciada desde 0 ✅", ephemeral=True)

@bot.tree.command(name="reiniciar-inscripcion", description="Reiniciar la inscripción de clubes desde 0")
async def reiniciar_inscripcion(interaction: discord.Interaction):
    if not es_dueno_o_admin(interaction):
        await interaction.response.send_message("Solo Dueño, Founder y Admin ❌", ephemeral=True)
        return
    data = cargar()
    servidor = data.setdefault(str(interaction.guild.id), {"clubes": []})
    servidor["clubes"] = []
    guardar_clubes(data)
    await actualizar_inscripcion(interaction.guild)
    await interaction.response.send_message("🗑️ Inscripción reiniciada desde 0/12 ✅", ephemeral=True)
BOOSTER_FILE = "booster_roles.json"

def load_boosters():
    return json.load(open(BOOSTER_FILE)) if os.path.exists(BOOSTER_FILE) else {}

def save_boosters(data):
    json.dump(data, open(BOOSTER_FILE, "w"))

class BoosterModal(discord.ui.Modal, title="Tu rol personalizado"):
    nombre = discord.ui.TextInput(label="Nombre del rol", max_length=30)
    color = discord.ui.TextInput(label="Color HEX, ejemplo: #9B30FF", max_length=7)
    icono = discord.ui.TextInput(label="Emoji de icono (opcional)", required=False, max_length=2)

    async def on_submit(self, interaction: discord.Interaction):
        if not interaction.user.premium_since:
            return await interaction.response.send_message("❌ Solo los que mejoren el servidor pueden usar esto.", ephemeral=True)
        try:
            colour = discord.Colour(int(self.color.value.replace("#", ""), 16))
        except:
            return await interaction.response.send_message("❌ Color mal puesto. Ejemplo: `#9B30FF`", ephemeral=True)

        data = load_boosters()
        key = f"{interaction.guild.id}:{interaction.user.id}"
        role = interaction.guild.get_role(data.get(key, 0))
        kwargs = dict(name=self.nombre.value, colour=colour, reason="Rol booster")
        if self.icono.value:
            kwargs["unicode_emoji"] = self.icono.value

        if role:
            await role.edit(**kwargs)
        else:
            role = await interaction.guild.create_role(**kwargs)
            await interaction.user.add_roles(role)
            data[key] = role.id
            save_boosters(data)

        pos = min(interaction.user.top_role.position + 1, interaction.guild.me.top_role.position - 1)
        await role.edit(position=max(pos, 1))
        await interaction.response.send_message(f"✅ Listo, tu rol es {role.mention}", ephemeral=True)

class BoosterView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Crear o editar mi rol", style=discord.ButtonStyle.primary, custom_id="boosters:rol")
    async def boton(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not interaction.user.premium_since:
            return await interaction.response.send_message("❌ Solo los **boosters** pueden usar este botón 💜", ephemeral=True)
        await interaction.response.send_modal(BoosterModal())

@bot.tree.command(name="boosters", description="Rol personalizado para boosters")
async def boosters(interaction: discord.Interaction):
    embed = discord.Embed(
        title="🎨 Tu rol personalizado",
        description="Ponle **nombre, color e icono** a tu propio rol. Se coloca justo encima del más alto que tengas, así que se ve su color.\n\n**Cómo se usa**\nPulsa el botón y rellena el formulario. Si ya tienes un rol, lo edita.\n\n**Quién puede**\nSolo los **boosters** del servidor. Si todavía no has boosteado, no podrás crearlo.",
        colour=0x9B30FF
    )
    embed.set_image(url="attachment://boosters.png")
    embed.set_footer(text="Nova League | Boosters")
    file = discord.File("IMG-20261224-WA6757.jpg", filename="boosters.png")
    await interaction.response.send_message(embed=embed, file=file, view=BoosterView())
TABLA_FILE = "tabla.json"

def load_tabla():
    if os.path.exists(TABLA_FILE):
        return json.load(open(TABLA_FILE))
    return {"equipos": {}, "procesados": [], "canal": None, "mensaje": None}

def save_tabla(d):
    json.dump(d, open(TABLA_FILE, "w"))

def equipo(d, nombre, emoji_id=None):
    e = d["equipos"].setdefault(nombre, {"pj":0,"w":0,"d":0,"l":0,"gf":0,"ga":0,"pts":0,"racha":[],"emoji":emoji_id})
    if emoji_id:
        e["emoji"] = emoji_id
    return e

def dibujar_tabla(d):
    equipos = sorted(d["equipos"].items(), key=lambda x: (-x[1]["pts"], -(x[1]["gf"]-x[1]["ga"]), -x[1]["gf"]))
    W, fila = 1320, 72
    H = 300 + max(len(equipos), 1) * fila + 40
    img = Image.new("RGB", (W, H), (35, 8, 70))
    dr = ImageDraw.Draw(img)
    for y in range(H):
        dr.line([(0, y), (W, y)], fill=(35 + int(60*y/H), 8, 70 + int(80*y/H)))

    def font(s):
        if not os.path.exists("Anton.ttf"):
            urllib.request.urlretrieve(
                "https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf",
                "Anton.ttf"
            )
        return ImageFont.truetype("Anton.ttf", s)

    dr.text((60, 35), "NOVA LEAGUE", font=font(82), fill="white")
    dr.text((63, 130), "Temporada 1", font=font(38), fill=(220, 180, 255))

    cols = [("POS",55),("CLUB",140),("PJ",600),("PG",665),("PE",730),("PP",795),("GF",860),("GC",925),("DG",990),("PTS",1060),("RACHA",1145)]
    y = 215
    dr.rounded_rectangle([40, y-12, W-40, y+48], 18, fill=(90, 30, 160))
    for t, x in cols:
        dr.text((x, y), t, font=font(26), fill="white")
    y += 70

    if not equipos:
        dr.text((60, y), "Todavia no hay resultados", font=font(34), fill="white")

    for i, (nombre, e) in enumerate(equipos, 1):
        dr.rounded_rectangle([40, y-8, W-40, y+52], 16, fill=(55,18,105) if i % 2 else (75,25,135))
        dr.text((65, y+5), str(i), font=font(32), fill="white")
        x_nombre = 140
        if e.get("emoji"):
            try:
                req = urllib.request.Request(
                    f"https://cdn.discordapp.com/emojis/{e['emoji']}.png?size=128",
                    headers={"User-Agent": "Mozilla/5.0"}
                )
                data = urllib.request.urlopen(req, timeout=5).read()
                escudo = Image.open(io.BytesIO(data)).convert("RGBA").resize((48, 48))
                img.paste(escudo, (140, y), escudo)
                x_nombre = 205
            except:
                pass
        dr.text((x_nombre, y+5), nombre[:20], font=font(30), fill="white")
        gd = e["gf"] - e["ga"]
        vals = [(e["pj"],600),(e["w"],665),(e["d"],730),(e["l"],795),(e["gf"],860),(e["ga"],925),(f"+{gd}" if gd > 0 else gd,990),(e["pts"],1060)]
        for v, x in vals:
            dr.text((x, y+5), str(v), font=font(30), fill="white")
        for j, r in enumerate(e["racha"][-5:]):
            c = (40,220,90) if r == "W" else (240,60,60) if r == "L" else (180,180,180)
            dr.ellipse([1145+j*20, y+14, 1159+j*20, y+28], fill=c)
        y += fila

    buf = io.BytesIO()
    img.save(buf, "PNG")
    buf.seek(0)
    return discord.File(buf, filename="tabla.png")

@bot.tree.command(name="tabla", description="Tabla de Nova League")
async def tabla(interaction: discord.Interaction):
    d = load_tabla()
    await interaction.response.send_message(file=dibujar_tabla(d))
    msg = await interaction.original_response()
    d["canal"], d["mensaje"] = msg.channel.id, msg.id
    save_tabla(d)

reiniciar = app_commands.Group(name="reiniciar", description="Reiniciar cosas")

@reiniciar.command(name="tabla", description="Borra la tabla y la deja en 0")
@app_commands.default_permissions(administrator=True)
async def reiniciar_tabla(interaction: discord.Interaction):
    d = load_tabla()
    d["equipos"] = {}
    d["procesados"] = []
    save_tabla(d)
    if d["canal"] and d["mensaje"]:
        try:
            canal = bot.get_channel(d["canal"])
            msg = await canal.fetch_message(d["mensaje"])
            await msg.edit(attachments=[dibujar_tabla(d)])
        except:
            pass
    await interaction.response.send_message("✅ Tabla reiniciada. Sin equipos, todo en 0.", ephemeral=True)

bot.tree.add_command(reiniciar)

@bot.event
async def on_raw_reaction_add(payload):
    if str(payload.emoji) != "💀" or payload.user_id == bot.user.id:
        return
    canal = bot.get_channel(payload.channel_id)
    if not canal or "resultados" not in canal.name:
        return
    miembro = canal.guild.get_member(payload.user_id)
    if not miembro or not miembro.guild_permissions.administrator:
        return
    d = load_tabla()
    if payload.message_id in d["procesados"]:
        return
    msg = await canal.fetch_message(payload.message_id)
    score = re.search(r"(\d+)\s*-\s*(\d+)", msg.content)
    stads = re.findall(r"STADS\s+(.+?)\s*(?:<a?:\w+:(\d+)>)?\s*$", msg.content, re.M)
    if not score or len(stads) < 2:
        return
    (n1, em1), (n2, em2) = stads[0], stads[1]
    g1, g2 = int(score.group(1)), int(score.group(2))
    e1 = equipo(d, n1.strip(), em1 or None)
    e2 = equipo(d, n2.strip(), em2 or None)
    for e, gf, ga in [(e1, g1, g2), (e2, g2, g1)]:
        e["pj"] += 1
        e["gf"] += gf
        e["ga"] += ga
    if g1 > g2:
        e1["w"] += 1; e1["pts"] += 3; e1["racha"].append("W")
        e2["l"] += 1; e2["racha"].append("L")
    elif g2 > g1:
        e2["w"] += 1; e2["pts"] += 3; e2["racha"].append("W")
        e1["l"] += 1; e1["racha"].append("L")
    else:
        for e in (e1, e2):
            e["d"] += 1; e["pts"] += 1; e["racha"].append("D")
    d["procesados"].append(payload.message_id)
    save_tabla(d)
    await msg.add_reaction("💀")
    if d["canal"] and d["mensaje"]:
        try:
            canal_tabla = bot.get_channel(d["canal"])
            msg_tabla = await canal_tabla.fetch_message(d["mensaje"])
            await msg_tabla.edit(attachments=[dibujar_tabla(d)])
        except Exception as e:
            print("No pude editar tabla:", e)
@bot.tree.command(name="registrar_escudo", description="Registra un equipo en la tabla")
@app_commands.describe(emoji="Emoji del equipo", nombre="Nombre del equipo")
@app_commands.default_permissions(administrator=True)
async def registrar(interaction: discord.Interaction, emoji: str, nombre: str):
    m = re.search(r"<a?:\w+:(\d+)>", emoji)
    if not m:
        await interaction.response.send_message("❌ Manda un emoji personalizado del server, no uno normal.", ephemeral=True)
        return
    d = load_tabla()
    equipo(d, nombre.strip().upper(), m.group(1))
    save_tabla(d)
    if d["canal"] and d["mensaje"]:
        try:
            canal = bot.get_channel(d["canal"])
            msg = await canal.fetch_message(d["mensaje"])
            await msg.edit(attachments=[dibujar_tabla(d)])
        except:
            pass
    await interaction.response.send_message(f"✅ {emoji} **{nombre.strip().upper()}** registrado en la tabla.", ephemeral=True)
import random
_cache_escudos = {}

def escudo_img(emoji_id, size=34):
    if not emoji_id:
        return None
    if emoji_id in _cache_escudos:
        return _cache_escudos[emoji_id].resize((size, size))
    try:
        req = urllib.request.Request(
            f"https://cdn.discordapp.com/emojis/{emoji_id}.png?size=128",
            headers={"User-Agent": "Mozilla/5.0"}
        )
        data = urllib.request.urlopen(req, timeout=5).read()
        img = Image.open(io.BytesIO(data)).convert("RGBA")
        _cache_escudos[emoji_id] = img
        return img.resize((size, size))
    except:
        return None

def hacer_jornadas(equipos):
    lista = equipos[:]
    if len(lista) % 2:
        lista.append(None)
    jornadas = []
    for _ in range(len(lista) - 1):
        jornada = []
        for i in range(len(lista) // 2):
            a, b = lista[i], lista[-(i + 1)]
            if a and b:
                jornada.append((a, b))
        jornadas.append(jornada)
        lista = [lista[0]] + [lista[-1]] + lista[1:-1]
    return jornadas[:11]

def dibujar_jornadas(d):
    equipos = list(d["equipos"].values())
    jornadas = hacer_jornadas(equipos)
    W, H = 1600, 1900
    img = Image.new("RGB", (W, H), (25, 5, 70))
    dr = ImageDraw.Draw(img, "RGBA")
    for y in range(H):
        c = int(70 - 45 * y / H)
        dr.line([(0, y), (W, y)], fill=(c // 2, 5, c + 40))
    random.seed(7)
    for _ in range(350):
        x, y, r = random.randint(0, W), random.randint(0, H), random.randint(1, 3)
        dr.ellipse([x-r, y-r, x+r, y+r], fill=(255, 255, 255, random.randint(90, 255)))
        if r == 3:
            dr.line([(x-9, y), (x+9, y)], fill=(255,255,255,140), width=1)
            dr.line([(x, y-9), (x, y+9)], fill=(255,255,255,140), width=1)
    bw, bh, gap_x, gap_y = 750, 285, 40, 28
    for idx, jornada in enumerate(jornadas):
        col = 0 if idx < 6 else 1
        row = idx if idx < 6 else idx - 6
        x = 30 + col * (bw + gap_x)
        y = 35 + row * (bh + gap_y)
        dr.rounded_rectangle([x, y+18, x+bw, y+bh], radius=22, fill=(8, 10, 45, 235), outline=(110, 170, 255), width=3)
        titulo = f"JORNADA {idx+1}"
        tw = dr.textlength(titulo, font=fuente(30, True))
        dr.rounded_rectangle([x+bw/2-tw/2-35, y, x+bw/2+tw/2+35, y+48], radius=24, fill=(8, 10, 45), outline=(110, 170, 255), width=3)
        dr.text((x+bw/2, y+24), titulo, font=fuente(30, True), fill="white", anchor="mm")
        for j, (a, b) in enumerate(jornada[:6]):
            my = y + 78 + j * 36
            for e, ex in [(a, x+22), (b, x+bw//2+55)]:
                esc = escudo_img(e.get("emoji"))
                if esc:
                    img.paste(esc, (ex, my-17), esc)
                dr.text((ex+44, my), e["nombre"][:19], font=fuente(23, True), fill="white", anchor="lm")
            res = d.get("resultados_jornadas", {})
            if f"{a['nombre']}|{b['nombre']}" in res:
                centro, color = res[f"{a['nombre']}|{b['nombre']}"], (255, 215, 0)
            elif f"{b['nombre']}|{a['nombre']}" in res:
                g = res[f"{b['nombre']}|{a['nombre']}"].split(" - ")
                centro, color = f"{g[1]} - {g[0]}", (255, 215, 0)
            else:
                centro, color = "vs", (180, 200, 255)
            dr.text((x+bw//2, my), centro, font=fuente(22, True), fill=color, anchor="mm")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    buf.seek(0)
    return discord.File(buf, "jornadas.png")

async def actualizar_tabla_msg():
    d = load_tabla()
    if d.get("canal") and d.get("mensaje"):
        try:
            canal = bot.get_channel(d["canal"])
            msg = await canal.fetch_message(d["mensaje"])
            await msg.edit(attachments=[dibujar_tabla(d)])
        except:
            pass

async def actualizar_jornadas():
    d = load_tabla()
    if d.get("jornadas_canal") and d.get("jornadas_mensaje"):
        try:
            canal = bot.get_channel(d["jornadas_canal"])
            msg = await canal.fetch_message(d["jornadas_mensaje"])
            await msg.edit(attachments=[dibujar_jornadas(d)])
        except:
            pass

@bot.tree.command(name="registrar", description="Registra un equipo en la tabla")
@app_commands.describe(emoji="Emoji del equipo", nombre="Nombre del equipo")
@app_commands.default_permissions(administrator=True)
async def registrar(interaction: discord.Interaction, emoji: str, nombre: str):
    m = re.search(r"<a?:\w+:(\d+)>", emoji)
    if not m:
        await interaction.response.send_message("❌ Manda un emoji personalizado del server, no uno normal.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    d = load_tabla()
    equipo(d, nombre.strip().upper(), m.group(1))
    save_tabla(d)
    await actualizar_tabla_msg()
    await actualizar_jornadas()
    await interaction.followup.send(f"✅ {emoji} **{nombre.strip().upper()}** registrado en la tabla.", ephemeral=True)

@bot.tree.command(name="registrar_jornadas", description="Registra un equipo para las jornadas")
@app_commands.describe(emoji="Emoji del equipo", nombre="Nombre del equipo")
@app_commands.default_permissions(administrator=True)
async def registrar_jornadas(interaction: discord.Interaction, emoji: str, nombre: str):
    m = re.search(r"<a?:\w+:(\d+)>", emoji)
    if not m:
        await interaction.response.send_message("❌ Manda un emoji personalizado del server.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    d = load_tabla()
    equipo(d, nombre.strip().upper(), m.group(1))
    save_tabla(d)
    await actualizar_tabla_msg()
    await actualizar_jornadas()
    await interaction.followup.send(f"✅ {emoji} **{nombre.strip().upper()}** registrado. Van {len(d['equipos'])}/12 equipos.", ephemeral=True)

import random
_cache_escudos = {}

def escudo_img(emoji_id, size=34):
    if not emoji_id:
        return None
    if emoji_id in _cache_escudos:
        return _cache_escudos[emoji_id].resize((size, size))
    try:
        req = urllib.request.Request(
            f"https://cdn.discordapp.com/emojis/{emoji_id}.png?size=128",
            headers={"User-Agent": "Mozilla/5.0"}
        )
        data = urllib.request.urlopen(req, timeout=5).read()
        img = Image.open(io.BytesIO(data)).convert("RGBA")
        _cache_escudos[emoji_id] = img
        return img.resize((size, size))
    except:
        return None

def hacer_jornadas(equipos):
    lista = equipos[:]
    if len(lista) % 2:
        lista.append(None)
    jornadas = []
    for _ in range(len(lista) - 1):
        jornada = []
        for i in range(len(lista) // 2):
            a, b = lista[i], lista[-(i + 1)]
            if a and b:
                jornada.append((a, b))
        jornadas.append(jornada)
        lista = [lista[0]] + [lista[-1]] + lista[1:-1]
    return jornadas[:11]

def dibujar_jornadas(d):
    equipos = list(d["equipos"].values())
    jornadas = hacer_jornadas(equipos)
    W, H = 1600, 1900
    img = Image.new("RGB", (W, H), (25, 5, 70))
    dr = ImageDraw.Draw(img, "RGBA")
    for y in range(H):
        c = int(70 - 45 * y / H)
        dr.line([(0, y), (W, y)], fill=(c // 2, 5, c + 40))
    random.seed(7)
    for _ in range(350):
        x, y, r = random.randint(0, W), random.randint(0, H), random.randint(1, 3)
        dr.ellipse([x-r, y-r, x+r, y+r], fill=(255, 255, 255, random.randint(90, 255)))
        if r == 3:
            dr.line([(x-9, y), (x+9, y)], fill=(255,255,255,140), width=1)
            dr.line([(x, y-9), (x, y+9)], fill=(255,255,255,140), width=1)
    bw, bh, gap_x, gap_y = 750, 285, 40, 28
    for idx, jornada in enumerate(jornadas):
        col = 0 if idx < 6 else 1
        row = idx if idx < 6 else idx - 6
        x = 30 + col * (bw + gap_x)
        y = 35 + row * (bh + gap_y)
        dr.rounded_rectangle([x, y+18, x+bw, y+bh], radius=22, fill=(8, 10, 45, 235), outline=(110, 170, 255), width=3)
        titulo = f"JORNADA {idx+1}"
        tw = dr.textlength(titulo, font=fuente(30, True))
        dr.rounded_rectangle([x+bw/2-tw/2-35, y, x+bw/2+tw/2+35, y+48], radius=24, fill=(8, 10, 45), outline=(110, 170, 255), width=3)
        dr.text((x+bw/2, y+24), titulo, font=fuente(30, True), fill="white", anchor="mm")
        for j, (a, b) in enumerate(jornada[:6]):
            my = y + 78 + j * 36
            for e, ex in [(a, x+22), (b, x+bw//2+55)]:
                esc = escudo_img(e.get("emoji"))
                if esc:
                    img.paste(esc, (ex, my-17), esc)
                dr.text((ex+44, my), e["nombre"][:19], font=fuente(23, True), fill="white", anchor="lm")
            res = d.get("resultados_jornadas", {})
            if f"{a['nombre']}|{b['nombre']}" in res:
                centro, color = res[f"{a['nombre']}|{b['nombre']}"], (255, 215, 0)
            elif f"{b['nombre']}|{a['nombre']}" in res:
                g = res[f"{b['nombre']}|{a['nombre']}"].split(" - ")
                centro, color = f"{g[1]} - {g[0]}", (255, 215, 0)
            else:
                centro, color = "vs", (180, 200, 255)
            dr.text((x+bw//2, my), centro, font=fuente(22, True), fill=color, anchor="mm")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    buf.seek(0)
    return discord.File(buf, "jornadas.png")

async def actualizar_tabla_msg():
    d = load_tabla()
    if d.get("canal") and d.get("mensaje"):
        try:
            canal = bot.get_channel(d["canal"])
            msg = await canal.fetch_message(d["mensaje"])
            await msg.edit(attachments=[dibujar_tabla(d)])
        except:
            pass

async def actualizar_jornadas():
    d = load_tabla()
    if d.get("jornadas_canal") and d.get("jornadas_mensaje"):
        try:
            canal = bot.get_channel(d["jornadas_canal"])
            msg = await canal.fetch_message(d["jornadas_mensaje"])
            await msg.edit(attachments=[dibujar_jornadas(d)])
        except:
            pass

@bot.tree.command(name="registrar_jornadas", description="Registra un equipo para las jornadas")
@app_commands.describe(emoji="Emoji del equipo", nombre="Nombre del equipo")
@app_commands.default_permissions(administrator=True)
async def registrar_jornadas(interaction: discord.Interaction, emoji: str, nombre: str):
    m = re.search(r"<a?:\w+:(\d+)>", emoji)
    if not m:
        await interaction.response.send_message("❌ Manda un emoji personalizado del server.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    d = load_tabla()
    equipo(d, nombre.strip().upper(), m.group(1))
    save_tabla(d)
    await actualizar_tabla_msg()
    await actualizar_jornadas()
    await interaction.followup.send(f"✅ {emoji} **{nombre.strip().upper()}** registrado. Van {len(d['equipos'])}/12 equipos.", ephemeral=True)

@bot.tree.command(name="generar_jornadas", description="Genera las 11 jornadas")
@app_commands.default_permissions(administrator=True)
async def generar_jornadas(interaction: discord.Interaction):
    d = load_tabla()
    if len(d["equipos"]) < 2:
        await interaction.response.send_message("❌ Primero registra equipos con /registrar_jornadas", ephemeral=True)
        return
    await interaction.response.defer()
    msg = await interaction.followup.send(file=dibujar_jornadas(d), wait=True)
    d["jornadas_canal"] = msg.channel.id
    d["jornadas_mensaje"] = msg.id
    save_tabla(d)

@bot.tree.command(name="cambiar_equipo", description="Cambia un equipo por otro nuevo")
@app_commands.describe(viejo="Nombre del equipo que se va", emoji="Emoji del equipo nuevo", nombre="Nombre del equipo nuevo")
@app_commands.default_permissions(administrator=True)
async def cambiar_equipo(interaction: discord.Interaction, viejo: str, emoji: str, nombre: str):
    m = re.search(r"<a?:\w+:(\d+)>", emoji)
    if not m:
        await interaction.response.send_message("❌ Manda un emoji personalizado del server.", ephemeral=True)
        return
    viejo, nombre = viejo.strip().upper(), nombre.strip().upper()
    d = load_tabla()
    if viejo not in d["equipos"]:
        await interaction.response.send_message(f"❌ No encontré a **{viejo}**. Escríbelo igualito a como está registrado.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    nuevos = {}
    for k, v in d["equipos"].items():
        if k == viejo:
            v = dict(v)
            v["nombre"], v["emoji"] = nombre, m.group(1)
            nuevos[nombre] = v
        else:
            nuevos[k] = v
    d["equipos"] = nuevos
    res = {}
    for k, v in d.get("resultados_jornadas", {}).items():
        res[k.replace(viejo, nombre)] = v
    d["resultados_jornadas"] = res
    save_tabla(d)
    await actualizar_tabla_msg()
    await actualizar_jornadas()
    await interaction.followup.send(f"✅ **{viejo}** salió, entró {emoji} **{nombre}** con sus mismos puntos y su mismo lugar en jornadas.", ephemeral=True)

@bot.event
async def on_reaction_add(reaction, user):
    if user.bot or str(reaction.emoji) != "⭐":
        return
    msg = reaction.message
    if "resultado" not in msg.channel.name.lower():
        return
    if not msg.guild.get_member(user.id).guild_permissions.administrator:
        return
    texto = msg.content or ""
    for emb in msg.embeds:
        texto += f" {emb.title or ''} {emb.description or ''}"
        for f in emb.fields:
            texto += f" {f.name} {f.value}"
    texto = texto.upper()
    d = load_tabla()
    encontrados = sorted(
        [n for n in d["equipos"] if n in texto],
        key=lambda n: texto.index(n)
    )
    marcador = re.search(r"(\d+)\s*[-:]\s*(\d+)", texto)
    if len(encontrados) < 2 or not marcador:
        return
    a, b = encontrados[0], encontrados[1]
    d.setdefault("resultados_jornadas", {})[f"{a}|{b}"] = f"{marcador.group(1)} - {marcador.group(2)}"
    save_tabla(d)
    await msg.add_reaction("⭐")
    await actualizar_jornadas()
bot.run(TOKEN)
