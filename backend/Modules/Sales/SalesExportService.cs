using System.Globalization;
using ClosedXML.Excel;
using Microsoft.EntityFrameworkCore;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;
using TecNM.Api.Core;
using TecNM.Api.Core.Entities;
using TecNM.Api.Core.Errors;
using TecNM.Api.Data;

namespace TecNM.Api.Modules.Sales;

/// <summary>
/// Documentos para llevar fuera del sistema: las ventas de un periodo en Excel (para cuentas y el contador)
/// y la nota de venta de un pedido en PDF (para mandarla al cliente o imprimirla).
/// </summary>
public sealed class SalesExportService(TecNMDbContext db, SalesService sales)
{
    public const string ExcelType = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
    public const string Ranch = "Rancho San Carlos y La Cremería San Carlos";
    public const string RanchPlace = "Castaños, Coahuila";
    private const int MaxDays = 366 * 3;
    private static readonly CultureInfo Mexico = CultureInfo.GetCultureInfo("es-MX");

    private static readonly Dictionary<string, string> StatusLabels = new()
    {
        [Order.Confirmed] = "Encargo", [Order.Delivered] = "Entregada", [Order.Cancelled] = "Cancelada",
    };

    private static readonly Dictionary<string, string> DeliveryLabels = new() { [Order.Pickup] = "Recoge el cliente", [Order.HomeDelivery] = "A domicilio" };

    private static readonly Dictionary<string, string> PaymentLabels = new()
    {
        ["cash"] = "Efectivo", ["transfer"] = "Transferencia", ["card"] = "Tarjeta", ["check"] = "Cheque",
    };

    /// <summary>Ventas cuya fecha de pedido cae en el periodo: una hoja por venta y otra con cada producto vendido.</summary>
    public async Task<(byte[] File, string Name)> ExportOrdersAsync(DateOnly? from, DateOnly? to, string? status, CancellationToken cancellationToken)
    {
        var end = to ?? RanchClock.Today;
        var start = from ?? new DateOnly(end.Year, end.Month, 1);
        if (start > end)
        {
            throw ApiException.BadRequest("La fecha inicial no puede ser posterior a la final.");
        }

        if (end.DayNumber - start.DayNumber > MaxDays)
        {
            throw ApiException.BadRequest("El periodo máximo para exportar es de 3 años.");
        }

        var filter = status?.Trim().ToLowerInvariant();
        if (filter is not (null or "" or "all" or Order.Confirmed or Order.Delivered or Order.Cancelled))
        {
            throw ApiException.BadRequest("El estado debe ser confirmed, delivered, cancelled o all.");
        }

        var query = db.Orders.AsNoTracking().Include(order => order.Customer)
            .Include(order => order.Items).ThenInclude(item => item.Product)
            .Where(order => order.OrderDate >= start && order.OrderDate <= end);
        if (filter is Order.Confirmed or Order.Delivered or Order.Cancelled)
        {
            query = query.Where(order => order.OrderStatus == filter);
        }

        var orders = await query.OrderBy(order => order.OrderDate).ThenBy(order => order.Id).ToListAsync(cancellationToken);
        var ids = orders.Select(order => order.Id).ToList();
        var folios = await db.Invoices.AsNoTracking().Where(invoice => ids.Contains(invoice.OrderId))
            .ToDictionaryAsync(invoice => invoice.OrderId, invoice => invoice.FiscalFolio, cancellationToken);
        var payments = await db.Payments.AsNoTracking().Where(payment => ids.Contains(payment.OrderId))
            .ToDictionaryAsync(payment => payment.OrderId, payment => payment.PaymentMethod, cancellationToken);
        var lines = (await sales.ToLinesAsync(orders.SelectMany(order => order.Items).ToList(), cancellationToken)).ToDictionary(line => line.Id);

        using var book = new XLWorkbook();
        var summary = book.Worksheets.Add("Ventas");
        Title(summary, $"Ventas del {Day(start)} al {Day(end)}", 9);
        Header(summary, 3, "Venta", "Fecha", "Cliente", "Estado", "Entrega", "Entregada el", "Forma de pago", "Productos", "Total", "Factura");
        var row = 4;
        foreach (var order in orders)
        {
            var info = SalesService.ToSummary(order, folios.GetValueOrDefault(order.Id));
            summary.Cell(row, 1).Value = order.Id;
            DateCell(summary.Cell(row, 2), order.OrderDate);
            summary.Cell(row, 3).Value = info.CustomerName;
            summary.Cell(row, 4).Value = StatusLabels.GetValueOrDefault(order.OrderStatus, order.OrderStatus);
            summary.Cell(row, 5).Value = DeliveryLabels.GetValueOrDefault(order.DeliveryType, order.DeliveryType);
            if (order.DeliveredOn is { } delivered)
            {
                DateCell(summary.Cell(row, 6), delivered);
            }

            summary.Cell(row, 7).Value = payments.TryGetValue(order.Id, out var method) ? PaymentLabels.GetValueOrDefault(method, method) : "";
            summary.Cell(row, 8).Value = info.ItemCount;
            MoneyCell(summary.Cell(row, 9), info.Total);
            summary.Cell(row, 10).Value = info.InvoiceFolio ?? "";
            row++;
        }

        // Total sin las canceladas: es lo que de verdad se vendió.
        summary.Cell(row, 8).Value = "Total vendido";
        summary.Cell(row, 8).Style.Font.Bold = true;
        MoneyCell(summary.Cell(row, 9), orders.Where(order => order.OrderStatus != Order.Cancelled).Sum(order => SalesService.ToSummary(order, null).Total));
        summary.Cell(row, 9).Style.Font.Bold = true;
        Finish(summary, 3, row - 1, [10, 12, 32, 12, 18, 13, 15, 11, 14, 16]);

        var detail = book.Worksheets.Add("Productos");
        Title(detail, $"Productos vendidos del {Day(start)} al {Day(end)}", 9);
        Header(detail, 3, "Venta", "Fecha", "Cliente", "Estado", "Producto", "Origen", "Cantidad", "Unidad", "Piezas", "Precio", "Importe");
        row = 4;
        foreach (var order in orders)
        {
            foreach (var item in order.Items.OrderBy(item => item.Id))
            {
                var line = lines[item.Id];
                detail.Cell(row, 1).Value = order.Id;
                DateCell(detail.Cell(row, 2), order.OrderDate);
                detail.Cell(row, 3).Value = order.Customer.LegalName;
                detail.Cell(row, 4).Value = StatusLabels.GetValueOrDefault(order.OrderStatus, order.OrderStatus);
                detail.Cell(row, 5).Value = line.ProductName;
                detail.Cell(row, 6).Value = line.Label;
                detail.Cell(row, 7).Value = line.Quantity;
                detail.Cell(row, 7).Style.NumberFormat.Format = "#,##0.###";
                detail.Cell(row, 8).Value = line.SaleUnit == Product.UnitPiece ? "pieza" : "kg";
                if (line.Pieces is { } pieces)
                {
                    detail.Cell(row, 9).Value = pieces;
                }

                MoneyCell(detail.Cell(row, 10), line.UnitPrice);
                MoneyCell(detail.Cell(row, 11), line.Total);
                row++;
            }
        }

        Finish(detail, 3, row - 1, [10, 12, 28, 12, 26, 40, 11, 9, 9, 12, 13]);

        using var stream = new MemoryStream();
        book.SaveAs(stream);
        return (stream.ToArray(), $"ventas-{start:yyyy-MM-dd}-a-{end:yyyy-MM-dd}.xlsx");
    }

    /// <summary>Nota de venta de un pedido en PDF. No es un comprobante fiscal.</summary>
    public async Task<(byte[] File, string Name)> OrderNoteAsync(int id, CancellationToken cancellationToken)
    {
        var order = await sales.GetOrderAsync(id, cancellationToken);
        var customer = await db.Customers.AsNoTracking().FirstAsync(item => item.Id == order.CustomerId, cancellationToken);

        var ink = Color.FromHex("#2B2118");
        var muted = Color.FromHex("#6B5B4B");
        var accent = Color.FromHex("#8F5810");
        var line = Color.FromHex("#E3D6C1");
        var file = Document.Create(document => document.Page(page =>
        {
            page.Size(PageSizes.Letter);
            page.Margin(40);
            page.DefaultTextStyle(text => text.FontSize(10).FontColor(ink));

            page.Header().PaddingBottom(18).Row(header =>
            {
                header.RelativeItem().Column(column =>
                {
                    column.Item().Text("Rancho San Carlos").FontSize(18).Bold().FontColor(accent);
                    column.Item().Text("La Cremería San Carlos · Ganadería y quesería").FontColor(muted);
                    column.Item().Text(RanchPlace).FontColor(muted);
                });
                header.ConstantItem(170).AlignRight().Column(column =>
                {
                    column.Item().AlignRight().Text("NOTA DE VENTA").FontSize(9).Bold().LetterSpacing(0.08f).FontColor(muted);
                    column.Item().AlignRight().Text($"#{order.Id}").FontSize(20).Bold();
                    column.Item().AlignRight().Text(Day(order.OrderDate)).FontColor(muted);
                    column.Item().AlignRight().Text(StatusLabels.GetValueOrDefault(order.Status, order.Status)).Bold().FontColor(accent);
                });
            });

            page.Content().Column(content =>
            {
                content.Spacing(16);
                content.Item().Border(1).BorderColor(line).Padding(12).Row(boxes =>
                {
                    boxes.RelativeItem().Column(column =>
                    {
                        column.Spacing(2);
                        column.Item().Text("CLIENTE").FontSize(8).Bold().FontColor(muted);
                        column.Item().Text(customer.LegalName).Bold();
                        if (!string.IsNullOrWhiteSpace(customer.Phone)) column.Item().Text($"Tel. {customer.Phone}");
                        if (!string.IsNullOrWhiteSpace(customer.Rfc)) column.Item().Text($"RFC {customer.Rfc}");
                        if (!string.IsNullOrWhiteSpace(customer.Address)) column.Item().Text(customer.Address).FontColor(muted);
                    });
                    boxes.ConstantItem(16);
                    boxes.RelativeItem().Column(column =>
                    {
                        column.Spacing(2);
                        column.Item().Text("ENTREGA").FontSize(8).Bold().FontColor(muted);
                        column.Item().Text(DeliveryLabels.GetValueOrDefault(order.DeliveryType, order.DeliveryType)).Bold();
                        if (order.DeliveredOn is { } delivered) column.Item().Text($"Entregada el {Day(delivered)}");
                        else if (order.EstimatedDeliveryDate is { } estimated) column.Item().Text($"Para el {Day(estimated)}");
                        if (!string.IsNullOrWhiteSpace(order.DeliveryAddress)) column.Item().Text(order.DeliveryAddress).FontColor(muted);
                    });
                });

                content.Item().Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(5);
                        columns.RelativeColumn(2);
                        columns.RelativeColumn(2);
                        columns.RelativeColumn(2);
                    });
                    table.Header(head =>
                    {
                        foreach (var (title, right) in new[] { ("Producto", false), ("Cantidad", true), ("Precio", true), ("Importe", true) })
                        {
                            var cell = head.Cell().BorderBottom(1.5f).BorderColor(ink).PaddingVertical(6);
                            (right ? cell.AlignRight() : cell).Text(title).Bold();
                        }
                    });
                    foreach (var item in order.Items)
                    {
                        var quantity = SalesService.Quantity(item.Quantity, item.SaleUnit).Replace(".", Mexico.NumberFormat.NumberDecimalSeparator);
                        if (item.Pieces is { } pieces && item.SaleUnit != Product.UnitPiece)
                        {
                            quantity += $" ({pieces} {(pieces == 1 ? "pieza" : "piezas")})";
                        }

                        table.Cell().BorderBottom(1).BorderColor(line).PaddingVertical(7).Column(column =>
                        {
                            column.Item().Text(item.ProductName).Bold();
                            column.Item().Text(item.Label).FontSize(8.5f).FontColor(muted);
                        });
                        table.Cell().BorderBottom(1).BorderColor(line).PaddingVertical(7).AlignRight().Text(quantity);
                        table.Cell().BorderBottom(1).BorderColor(line).PaddingVertical(7).AlignRight()
                            .Text($"{Money(item.UnitPrice)} / {(item.SaleUnit == Product.UnitPiece ? "pieza" : "kg")}");
                        table.Cell().BorderBottom(1).BorderColor(line).PaddingVertical(7).AlignRight().Text(Money(item.Total));
                    }
                });

                content.Item().AlignRight().Width(220).Column(totals =>
                {
                    totals.Spacing(4);
                    totals.Item().Row(total =>
                    {
                        total.RelativeItem().Text("Total").FontSize(13).Bold();
                        total.RelativeItem().AlignRight().Text(Money(order.Total)).FontSize(13).Bold();
                    });
                    if (order.Payment is { } payment)
                    {
                        totals.Item().Row(paid =>
                        {
                            paid.RelativeItem().Text($"Pagado ({PaymentLabels.GetValueOrDefault(payment.Method, payment.Method).ToLowerInvariant()})").FontColor(muted);
                            paid.RelativeItem().AlignRight().Text(Money(payment.Amount)).FontColor(muted);
                        });
                    }

                    if (order.Invoice is { } invoice)
                    {
                        totals.Item().Text($"Factura {invoice.FiscalFolio}").FontColor(muted);
                    }
                });

                if (!string.IsNullOrWhiteSpace(order.Notes))
                {
                    content.Item().Column(notes =>
                    {
                        notes.Item().Text("NOTAS").FontSize(8).Bold().FontColor(muted);
                        notes.Item().Text(order.Notes);
                    });
                }
            });

            page.Footer().Row(footer =>
            {
                footer.RelativeItem().Text("Gracias por su compra. Este documento no es un comprobante fiscal.").FontSize(8).FontColor(muted);
                footer.ConstantItem(80).AlignRight().Text(text =>
                {
                    text.DefaultTextStyle(style => style.FontSize(8).FontColor(muted));
                    text.Span("Página ");
                    text.CurrentPageNumber();
                    text.Span(" de ");
                    text.TotalPages();
                });
            });
        })).GeneratePdf();

        return (file, $"nota-de-venta-{order.Id}.pdf");
    }

    internal static void Title(IXLWorksheet sheet, string title, int width)
    {
        sheet.Cell(1, 1).Value = title;
        sheet.Cell(1, 1).Style.Font.Bold = true;
        sheet.Cell(1, 1).Style.Font.FontSize = 14;
        sheet.Cell(2, 1).Value = $"{Ranch} · generado el {Day(RanchClock.Today)}";
        sheet.Cell(2, 1).Style.Font.FontColor = XLColor.FromHtml("#6B5B4B");
    }

    internal static void Header(IXLWorksheet sheet, int row, params string[] titles)
    {
        for (var index = 0; index < titles.Length; index++)
        {
            var cell = sheet.Cell(row, index + 1);
            cell.Value = titles[index];
            cell.Style.Font.Bold = true;
            cell.Style.Font.FontColor = XLColor.White;
            cell.Style.Fill.BackgroundColor = XLColor.FromHtml("#8F5810");
        }
    }

    /// <summary>Encabezado fijo, filtros, anchos y bordes ligeros.</summary>
    internal static void Finish(IXLWorksheet sheet, int headerRow, int lastRow, int[] widths)
    {
        for (var index = 0; index < widths.Length; index++)
        {
            sheet.Column(index + 1).Width = widths[index];
        }

        var range = sheet.Range(headerRow, 1, Math.Max(headerRow, lastRow), widths.Length);
        range.SetAutoFilter();
        range.Style.Border.InsideBorder = XLBorderStyleValues.Hair;
        range.Style.Border.OutsideBorder = XLBorderStyleValues.Thin;
        range.Style.Border.InsideBorderColor = XLColor.FromHtml("#E3D6C1");
        range.Style.Border.OutsideBorderColor = XLColor.FromHtml("#E3D6C1");
        range.Style.Alignment.Vertical = XLAlignmentVerticalValues.Top;
        sheet.SheetView.FreezeRows(headerRow);
    }

    private static void DateCell(IXLCell cell, DateOnly date)
    {
        cell.Value = date.ToDateTime(TimeOnly.MinValue);
        cell.Style.DateFormat.Format = "dd/mm/yyyy";
    }

    private static void MoneyCell(IXLCell cell, decimal amount)
    {
        cell.Value = amount;
        cell.Style.NumberFormat.Format = "$#,##0.00";
    }

    internal static string Day(DateOnly date) => date.ToString("d 'de' MMMM 'de' yyyy", Mexico);

    private static string Money(decimal amount) => amount.ToString("C2", Mexico);
}
