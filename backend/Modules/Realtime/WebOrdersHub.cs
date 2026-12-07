using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.SignalR;
using Microsoft.EntityFrameworkCore;
using TecNM.Api.Core.Security;
using TecNM.Api.Data;

namespace TecNM.Api.Modules.Realtime;

/// <summary>
/// Avisos en tiempo real de los pedidos de la página (SignalR, ruta /api/hubs/web-orders).
/// Panel: quien vende queso (sales.cheese) entra solo al grupo «panel» y recibe webOrderCreated y webOrderChanged.
/// Página pública (sin sesión): el cliente sigue sus pedidos con folio y teléfono (WatchOrder) y recibe orderStatus.
/// </summary>
[AllowAnonymous]
public sealed class WebOrdersHub(TecNMDbContext db) : Hub
{
    public const string Path = "/api/hubs/web-orders";
    public const string PanelGroup = "panel";
    private const int MaxWatchCalls = 10;

    public static string OrderGroup(string folio) => $"folio:{folio.Trim().ToUpperInvariant()}";

    public override async Task OnConnectedAsync()
    {
        if (Context.User?.HasClaim(CurrentUser.PermissionClaim, Permissions.SalesCheese) == true)
        {
            await Groups.AddToGroupAsync(Context.ConnectionId, PanelGroup);
        }

        await base.OnConnectedAsync();
    }

    /// <summary>Seguir un pedido: el teléfono debe coincidir (últimos 10 dígitos). Devuelve false si no coincide.</summary>
    public async Task<bool> WatchOrder(string folio, string phone)
    {
        // Pocos intentos por conexión: no sirve para adivinar folios.
        var calls = Context.Items.TryGetValue("watch", out var value) && value is int count ? count + 1 : 1;
        Context.Items["watch"] = calls;
        if (calls > MaxWatchCalls || string.IsNullOrWhiteSpace(folio) || folio.Length > 20)
        {
            return false;
        }

        var digits = new string((phone ?? "").Where(char.IsDigit).ToArray());
        if (digits.Length < 10)
        {
            return false;
        }

        var normalized = folio.Trim().ToUpperInvariant();
        var stored = await db.WebOrders.AsNoTracking().Where(order => order.Folio == normalized).Select(order => order.Phone).FirstOrDefaultAsync();
        if (stored is null || !new string(stored.Where(char.IsDigit).ToArray()).EndsWith(digits[^10..]))
        {
            return false;
        }

        await Groups.AddToGroupAsync(Context.ConnectionId, OrderGroup(normalized));
        return true;
    }
}
