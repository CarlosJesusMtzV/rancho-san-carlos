namespace TecNM.Api.Modules.Attendance;

/// <summary>Un pase de lista en la lista: cuántos vinieron y cuántos faltaron.</summary>
public sealed record AttendanceSummary(int Id, DateOnly CheckDate, string? Feed, string? Notes, int Present, int Absent);

public sealed record AttendancePage(int Total, int Page, int PageSize, IReadOnlyList<AttendanceSummary> Items);

/// <summary>Un bovino en un pase de lista.</summary>
public sealed record AttendanceAnimal(int AnimalId, string VisualTag, string? Name, string? Markings, bool Present, bool Active);

public sealed record AttendanceDetail(int Id, DateOnly CheckDate, string? Feed, string? Notes, int Present, int Absent,
    IReadOnlyList<AttendanceAnimal> Animals);

/// <summary>Bovino activo que faltó en el último pase de lista donde aparece: cuántas veces seguidas y cuándo vino por última vez.</summary>
public sealed record MissingAnimal(int AnimalId, string VisualTag, string? Name, int Absences, DateOnly? LastSeen);

/// <summary>Cómo le fue a un animal en sus últimos pases de lista (del más reciente al más viejo).</summary>
public sealed record AnimalAttendanceItem(int CheckId, DateOnly CheckDate, bool Present);

public sealed record AttendanceMark(int AnimalId, bool Present);

/// <summary>
/// Registrar o corregir un pase de lista. Animals: cada bovino activo con si vino o no; los que no se manden no se cuentan
/// en ese día. Feed: lo que se le echó (opcional), por ejemplo «4 bultos de pollinaza».
/// </summary>
public sealed record SaveAttendanceRequest(DateOnly? CheckDate, string? Feed, string? Notes, IReadOnlyList<AttendanceMark>? Animals);
