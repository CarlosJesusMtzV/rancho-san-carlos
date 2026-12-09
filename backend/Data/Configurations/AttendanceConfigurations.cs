using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using TecNM.Api.Core.Entities;

namespace TecNM.Api.Data.Configurations;

public sealed class AttendanceCheckConfiguration : IEntityTypeConfiguration<AttendanceCheck>
{
    public void Configure(EntityTypeBuilder<AttendanceCheck> builder)
    {
        builder.ToTable("attendance_checks");
        builder.HasMany(check => check.Entries).WithOne(entry => entry.AttendanceCheck).HasForeignKey(entry => entry.AttendanceCheckId);
        builder.HasQueryFilter(check => check.DeletedAt == null);
    }
}

public sealed class AttendanceEntryConfiguration : IEntityTypeConfiguration<AttendanceEntry>
{
    public void Configure(EntityTypeBuilder<AttendanceEntry> builder)
    {
        builder.ToTable("attendance_entries");
        builder.HasOne(entry => entry.Animal).WithMany().HasForeignKey(entry => entry.AnimalId);
        builder.HasQueryFilter(entry => entry.DeletedAt == null);
    }
}
