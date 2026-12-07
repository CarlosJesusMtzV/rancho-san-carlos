using Microsoft.AspNetCore.SignalR;
using TecNM.Api.Modules.WebOrders;

namespace TecNM.Api.Modules.Realtime;

/// <summary>Lo que el panel recibe de un pedido de la página.</summary>
public sealed record WebOrderEvent(int Id, string Folio, string Status, string CustomerName, decimal TotalKg);

/// <summary>Envía los avisos del hub. Si falla, el pedido ya quedó guardado: solo se registra en el log.</summary>
public sealed class WebOrderNotifier(IHubContext<WebOrdersHub> hub, ILogger<WebOrderNotifier> logger)
{
    public Task CreatedAsync(WebOrderEvent order, PublicOrderStatus status) =>
        SendAsync("webOrderCreated", order, status);

    public Task ChangedAsync(WebOrderEvent order, PublicOrderStatus status) =>
        SendAsync("webOrderChanged", order, status);

    private async Task SendAsync(string panelEvent, WebOrderEvent order, PublicOrderStatus status)
    {
        try
        {
            await hub.Clients.Group(WebOrdersHub.PanelGroup).SendAsync(panelEvent, order);
            await hub.Clients.Group(WebOrdersHub.OrderGroup(order.Folio)).SendAsync("orderStatus", status);
        }
        catch (Exception exception)
        {
            logger.LogWarning(exception, "No se pudo avisar en tiempo real del pedido {Folio}.", order.Folio);
        }
    }
}
