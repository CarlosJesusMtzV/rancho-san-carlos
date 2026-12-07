namespace TecNM.Api.Modules.Dashboard;

/// <summary>Tablero del dueño. Cada sección es null si el rol del usuario no la incluye.</summary>
public sealed record DashboardSummary(
    DateOnly Today,
    HerdSection? Herd,
    CheeseSection? Cheese,
    SalesSection? Sales,
    HealthSection? Health,
    MilkingSection? Milking);

public sealed record HerdGroup(string Label, int Count);

public sealed record HerdSection(int CattleTotal, IReadOnlyList<HerdGroup> Cattle, int GoatsTotal, IReadOnlyList<HerdGroup> Goats,
    int CalvesForSale, int CalvesReady, int KidsForSale, int KidsReady);

public sealed record CheeseStockLine(string Sku, string Name, string SaleUnit, decimal Available, long? PiecesLeft);

public sealed record CheeseSection(IReadOnlyList<CheeseStockLine> Products, DateOnly? LastBatchOn);

public sealed record SalesSection(int PendingOrders, int DueSoon, int WebPending, int WebConfirmed, decimal? MonthTotal);

public sealed record WithdrawalLine(int AnimalId, string VisualTag, string Species, DateOnly? MilkAllowedFrom, DateOnly? MeatAllowedFrom);

public sealed record HealthSection(int MilkWithdrawals, int MeatWithdrawals, IReadOnlyList<WithdrawalLine> Animals);

public sealed record MilkingSection(DateOnly? LastDay, decimal LastDayLiters, int LastDayGoats, decimal PurchasedLastDay, decimal WeekAverage);

/// <summary>Una serie de la gráfica: un valor por periodo.</summary>
public sealed record ChartSeries(string Key, string Label, IReadOnlyList<decimal> Values);

public sealed record StoreConsumption(int CustomerId, string Name, int Deliveries, int Pieces, decimal Kg, decimal? AvgKgPerPiece, IReadOnlyList<decimal> KgByPeriod);

/// <summary>
/// Gráficas por día, semana, mes o año en el rango From–To. Cada grupo de series es null sin permiso o si no se pidió.
/// PartialFirst/PartialLast: el primer o el último periodo no está completo dentro del rango.
/// </summary>
public sealed record DashboardCharts(
    string Group,
    IReadOnlyList<DateOnly> Periods,
    IReadOnlyList<string> Labels,
    IReadOnlyList<ChartSeries>? Births,
    IReadOnlyList<ChartSeries>? Milking,
    IReadOnlyList<ChartSeries>? MilkPurchases,
    IReadOnlyList<ChartSeries>? Batches,
    IReadOnlyList<ChartSeries>? CheeseSold,
    IReadOnlyList<ChartSeries>? Asadero,
    IReadOnlyList<StoreConsumption>? Stores,
    IReadOnlyList<ChartSeries>? BatchPieces,
    DateOnly From,
    DateOnly To,
    bool PartialFirst,
    bool PartialLast);
