"""
KPI tracker for the invoice processing pipeline.

Computes the metrics used to validate the prototype against the
business case targets.
"""
from dataclasses import dataclass, field
from statistics import mean

from .models import InvoiceStatus, ProcessingResult


@dataclass
class KPIReport:
    # Volume
    total_invoices: int = 0

    # Straight-through processing (target: >60%)
    approved: int = 0
    rejected: int = 0
    escalated: int = 0

    # Processing speed (target: <2 min auto, <10 min human-reviewed)
    processing_times_ms: list[float] = field(default_factory=list)

    # Quality
    false_positives: int = 0   # valid invoices rejected (requires ground truth)
    escalation_reasons: dict[str, int] = field(default_factory=dict)

    @property
    def stp_rate(self) -> float:
        """Straight-Through Processing rate — invoices approved without human touch."""
        if self.total_invoices == 0:
            return 0.0
        return self.approved / self.total_invoices

    @property
    def rejection_rate(self) -> float:
        if self.total_invoices == 0:
            return 0.0
        return self.rejected / self.total_invoices

    @property
    def escalation_rate(self) -> float:
        if self.total_invoices == 0:
            return 0.0
        return self.escalated / self.total_invoices

    @property
    def avg_processing_time_ms(self) -> float:
        if not self.processing_times_ms:
            return 0.0
        return mean(self.processing_times_ms)

    def print_report(self) -> None:
        print("\n" + "=" * 60)
        print("  INVOICE PROCESSING — KPI DASHBOARD")
        print("=" * 60)
        print(f"  Total invoices processed : {self.total_invoices}")
        print(f"  Auto-approved (STP)      : {self.approved}  ({self.stp_rate:.0%})  [target: >60%]")
        print(f"  Rejected (returned)      : {self.rejected}  ({self.rejection_rate:.0%})")
        print(f"  Escalated to Finance     : {self.escalated}  ({self.escalation_rate:.0%})  [target: <15%]")
        print()
        print(f"  Avg. processing time     : {self.avg_processing_time_ms:.0f}ms  ({self.avg_processing_time_ms/1000:.1f}s)  [target: <120s]")
        print()
        if self.escalation_reasons:
            print("  Escalation breakdown:")
            for reason, count in sorted(self.escalation_reasons.items(), key=lambda x: -x[1]):
                print(f"    {reason:<35} {count}")
        print("=" * 60)


def build_kpi_report(results: list[ProcessingResult]) -> KPIReport:
    report = KPIReport(total_invoices=len(results))
    for r in results:
        report.processing_times_ms.append(r.processing_time_ms)
        if r.status == InvoiceStatus.APPROVED:
            report.approved += 1
        elif r.status == InvoiceStatus.REJECTED:
            report.rejected += 1
        elif r.status == InvoiceStatus.ESCALATED:
            report.escalated += 1
            if r.escalation_reason:
                key = r.escalation_reason.value
                report.escalation_reasons[key] = report.escalation_reasons.get(key, 0) + 1
    return report
