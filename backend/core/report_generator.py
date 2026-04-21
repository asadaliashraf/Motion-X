"""
Report Generator Module for Motion X
Creates PDF reports with analysis summary, movement details, and efficiency metrics
"""
import io
from typing import List, Dict, Optional
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, Image, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

import config
from gsd_matcher import AnalyzedMovement, ReviewStatus, MovementMatcher
from video_annotator import get_movement_efficiency_summary


class GSDReportGenerator:
    """Generates PDF reports for Motion X analysis"""

    def __init__(self):
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()

    def _setup_custom_styles(self):
        """Setup custom paragraph styles"""
        self.styles.add(ParagraphStyle(
            name='ReportTitle',
            parent=self.styles['Title'],
            fontSize=24,
            spaceAfter=30,
            textColor=colors.HexColor('#1a1a2e'),
            alignment=TA_CENTER
        ))

        self.styles.add(ParagraphStyle(
            name='SectionHeader',
            parent=self.styles['Heading1'],
            fontSize=16,
            spaceBefore=20,
            spaceAfter=10,
            textColor=colors.HexColor('#16213e'),
            borderWidth=1,
            borderColor=colors.HexColor('#0f3460'),
            borderPadding=5
        ))

        self.styles.add(ParagraphStyle(
            name='SubSection',
            parent=self.styles['Heading2'],
            fontSize=12,
            spaceBefore=15,
            spaceAfter=8,
            textColor=colors.HexColor('#0f3460')
        ))

        self.styles.add(ParagraphStyle(
            name='MetricValue',
            parent=self.styles['Normal'],
            fontSize=20,
            textColor=colors.HexColor('#e94560'),
            alignment=TA_CENTER,
            spaceAfter=5
        ))

        self.styles.add(ParagraphStyle(
            name='MetricLabel',
            parent=self.styles['Normal'],
            fontSize=10,
            textColor=colors.HexColor('#666666'),
            alignment=TA_CENTER
        ))

        self.styles.add(ParagraphStyle(
            name='Efficient',
            parent=self.styles['Normal'],
            textColor=colors.HexColor('#28a745')
        ))

        self.styles.add(ParagraphStyle(
            name='Inefficient',
            parent=self.styles['Normal'],
            textColor=colors.HexColor('#dc3545')
        ))

        self.styles.add(ParagraphStyle(
            name='Warning',
            parent=self.styles['Normal'],
            textColor=colors.HexColor('#ffc107')
        ))

    def generate_report(
        self,
        movements: List[AnalyzedMovement],
        video_info: Dict = None,
        output_path: str = None
    ) -> bytes:
        """
        Generate a PDF report for the analysis

        Args:
            movements: List of analyzed movements
            video_info: Optional video metadata
            output_path: Optional file path to save PDF

        Returns:
            PDF content as bytes
        """
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=72
        )

        # Build content
        story = []

        # Title page content
        story.append(Paragraph("Motion X Analysis Report", self.styles['ReportTitle']))
        story.append(Spacer(1, 20))

        # Report metadata
        report_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        story.append(Paragraph(f"Generated: {report_date}", self.styles['Normal']))

        if video_info:
            story.append(Paragraph(f"Video Duration: {video_info.get('duration_seconds', 0):.1f}s", self.styles['Normal']))
            story.append(Paragraph(f"Resolution: {video_info.get('resolution', 'N/A')}", self.styles['Normal']))

        story.append(Spacer(1, 30))
        story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#0f3460')))
        story.append(Spacer(1, 20))

        # Summary section
        story.extend(self._create_summary_section(movements))

        # Efficiency analysis section
        story.append(PageBreak())
        story.extend(self._create_efficiency_section(movements))

        # Movement details section
        story.append(PageBreak())
        story.extend(self._create_movement_details_section(movements))

        # Inefficient movements section
        story.extend(self._create_inefficient_movements_section(movements))

        # Build PDF
        doc.build(story)

        pdf_content = buffer.getvalue()
        buffer.close()

        # Save to file if path provided
        if output_path:
            with open(output_path, 'wb') as f:
                f.write(pdf_content)

        return pdf_content

    def _create_summary_section(self, movements: List[AnalyzedMovement]) -> List:
        """Create summary section with key metrics"""
        elements = []

        elements.append(Paragraph("Analysis Summary", self.styles['SectionHeader']))
        elements.append(Spacer(1, 15))

        # Calculate metrics
        matcher = MovementMatcher()
        cycle_time = matcher.calculate_cycle_time(movements)
        efficiency = get_movement_efficiency_summary(movements)
        review_summary = matcher.get_review_summary(movements)

        # Key metrics table
        metrics_data = [
            [
                self._create_metric_cell("Total Movements", str(len(movements))),
                self._create_metric_cell("Total TMU", f"{cycle_time['total_tmu']:.1f}"),
                self._create_metric_cell("Cycle Time", f"{cycle_time['total_seconds']:.2f}s"),
                self._create_metric_cell("Efficiency", f"{efficiency['efficiency_percentage']:.0f}%")
            ]
        ]

        metrics_table = Table(metrics_data, colWidths=[120, 120, 120, 120])
        metrics_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#0f3460')),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc')),
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8f9fa')),
            ('TOPPADDING', (0, 0), (-1, -1), 15),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 15),
        ]))

        elements.append(metrics_table)
        elements.append(Spacer(1, 20))

        # Review status breakdown
        elements.append(Paragraph("Review Status", self.styles['SubSection']))

        status_data = [
            ['Status', 'Count', 'Percentage'],
            ['Auto-Accepted', str(review_summary.get('auto_accepted', 0)),
             f"{(review_summary.get('auto_accepted', 0) / len(movements) * 100):.1f}%" if movements else "0%"],
            ['Confirmed', str(review_summary.get('confirmed', 0)),
             f"{(review_summary.get('confirmed', 0) / len(movements) * 100):.1f}%" if movements else "0%"],
            ['Modified', str(review_summary.get('modified', 0)),
             f"{(review_summary.get('modified', 0) / len(movements) * 100):.1f}%" if movements else "0%"],
            ['Pending', str(review_summary.get('pending', 0)),
             f"{(review_summary.get('pending', 0) / len(movements) * 100):.1f}%" if movements else "0%"],
        ]

        status_table = Table(status_data, colWidths=[200, 100, 100])
        status_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f3460')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('TOPPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8f9fa')),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#cccccc')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8f9fa')]),
        ]))

        elements.append(status_table)

        return elements

    def _create_metric_cell(self, label: str, value: str) -> Table:
        """Create a metric display cell"""
        data = [
            [Paragraph(value, self.styles['MetricValue'])],
            [Paragraph(label, self.styles['MetricLabel'])]
        ]
        return Table(data, colWidths=[100])

    def _create_efficiency_section(self, movements: List[AnalyzedMovement]) -> List:
        """Create efficiency analysis section"""
        elements = []

        elements.append(Paragraph("Efficiency Analysis", self.styles['SectionHeader']))
        elements.append(Spacer(1, 15))

        efficiency = get_movement_efficiency_summary(movements)

        # Efficiency breakdown
        efficiency_data = [
            ['Category', 'Count', 'Percentage', 'Description'],
            ['Efficient', str(efficiency['efficient_count']),
             f"{efficiency['efficient_count'] / len(movements) * 100:.1f}%" if movements else "0%",
             'Completed within GSD time'],
            ['Slow', str(efficiency['slow_count']),
             f"{efficiency['slow_count'] / len(movements) * 100:.1f}%" if movements else "0%",
             'Up to 50% over GSD time'],
            ['Inefficient', str(efficiency['inefficient_count']),
             f"{efficiency['inefficient_count'] / len(movements) * 100:.1f}%" if movements else "0%",
             'More than 50% over GSD time'],
        ]

        eff_table = Table(efficiency_data, colWidths=[100, 80, 100, 200])
        eff_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f3460')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('ALIGN', (3, 1), (3, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('TOPPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, 1), colors.HexColor('#d4edda')),  # Green for efficient
            ('BACKGROUND', (0, 2), (-1, 2), colors.HexColor('#fff3cd')),  # Yellow for slow
            ('BACKGROUND', (0, 3), (-1, 3), colors.HexColor('#f8d7da')),  # Red for inefficient
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#cccccc')),
        ]))

        elements.append(eff_table)
        elements.append(Spacer(1, 20))

        # Time analysis
        elements.append(Paragraph("Time Analysis", self.styles['SubSection']))

        time_saved = efficiency['total_time_saved']
        time_lost = efficiency['total_time_lost']
        net_time = time_lost - time_saved

        time_data = [
            ['Metric', 'Value'],
            ['Time Saved (efficient movements)', f"{time_saved:.2f} seconds"],
            ['Time Lost (slow/inefficient movements)', f"{time_lost:.2f} seconds"],
            ['Net Time Difference', f"{net_time:+.2f} seconds"],
        ]

        time_table = Table(time_data, colWidths=[250, 150])
        time_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f3460')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('TOPPADDING', (0, 0), (-1, 0), 12),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#cccccc')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8f9fa')]),
        ]))

        elements.append(time_table)

        return elements

    def _create_movement_details_section(self, movements: List[AnalyzedMovement]) -> List:
        """Create detailed movement breakdown section"""
        elements = []

        elements.append(Paragraph("Movement Details", self.styles['SectionHeader']))
        elements.append(Spacer(1, 15))

        # Movement table
        table_data = [
            ['#', 'Time', 'GSD Code', 'TMU', 'Actual', 'GSD Time', 'Status']
        ]

        for m in movements:
            gsd_time = m.assigned_tmu * config.TMU_TO_SECONDS if m.assigned_tmu > 0 else 0

            # Determine status color indicator
            if m.assigned_tmu > 0 and m.duration > 0:
                ratio = m.duration / gsd_time if gsd_time > 0 else 1
                if ratio <= 1.0:
                    status = "OK"
                elif ratio <= 1.5:
                    status = "SLOW"
                else:
                    status = "INEFFICIENT"
            else:
                status = "-"

            table_data.append([
                str(m.segment_id),
                f"{m.start_time:.1f}-{m.end_time:.1f}s",
                m.assigned_code or "UNASSIGNED",
                f"{m.assigned_tmu:.0f}" if m.assigned_tmu > 0 else "-",
                f"{m.duration:.2f}s",
                f"{gsd_time:.2f}s" if gsd_time > 0 else "-",
                status
            ])

        # Split into chunks if too many rows
        chunk_size = 25
        for i in range(0, len(table_data), chunk_size):
            chunk = [table_data[0]] + table_data[i+1:i+chunk_size+1] if i > 0 else table_data[:chunk_size+1]

            if i > 0:
                elements.append(PageBreak())
                elements.append(Paragraph("Movement Details (continued)", self.styles['SubSection']))

            movement_table = Table(chunk, colWidths=[30, 80, 80, 50, 60, 60, 80])
            movement_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f3460')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
                ('TOPPADDING', (0, 0), (-1, 0), 10),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc')),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8f9fa')]),
            ]))

            # Color code status column
            for row_idx, row in enumerate(chunk[1:], start=1):
                if row[6] == "INEFFICIENT":
                    movement_table.setStyle(TableStyle([
                        ('TEXTCOLOR', (6, row_idx), (6, row_idx), colors.HexColor('#dc3545')),
                        ('FONTNAME', (6, row_idx), (6, row_idx), 'Helvetica-Bold'),
                    ]))
                elif row[6] == "SLOW":
                    movement_table.setStyle(TableStyle([
                        ('TEXTCOLOR', (6, row_idx), (6, row_idx), colors.HexColor('#ffc107')),
                    ]))
                elif row[6] == "OK":
                    movement_table.setStyle(TableStyle([
                        ('TEXTCOLOR', (6, row_idx), (6, row_idx), colors.HexColor('#28a745')),
                    ]))

            elements.append(movement_table)
            elements.append(Spacer(1, 10))

        return elements

    def _create_inefficient_movements_section(self, movements: List[AnalyzedMovement]) -> List:
        """Create section highlighting inefficient movements for improvement"""
        elements = []

        efficiency = get_movement_efficiency_summary(movements)
        inefficient = efficiency['inefficient_movements']

        if not inefficient:
            return elements

        elements.append(PageBreak())
        elements.append(Paragraph("Movements Requiring Attention", self.styles['SectionHeader']))
        elements.append(Spacer(1, 10))

        elements.append(Paragraph(
            "The following movements exceeded the GSD standard time by more than 50%. "
            "These should be reviewed for potential process improvements.",
            self.styles['Normal']
        ))
        elements.append(Spacer(1, 15))

        for i, m in enumerate(inefficient, 1):
            # Movement header
            elements.append(Paragraph(
                f"{i}. Segment {m['segment_id']}: {m['code']}",
                self.styles['SubSection']
            ))

            # Details
            details = f"""
            <b>Description:</b> {m['description'][:100]}{'...' if len(m['description']) > 100 else ''}<br/>
            <b>Actual Time:</b> {m['actual_time']:.2f}s<br/>
            <b>GSD Standard Time:</b> {m['gsd_time']:.2f}s<br/>
            <b>Efficiency Ratio:</b> {m['ratio']:.0%} (Target: 100%)<br/>
            <b>Time Lost:</b> {m['time_lost']:.2f}s
            """

            elements.append(Paragraph(details, self.styles['Normal']))
            elements.append(Spacer(1, 10))

            # Visual efficiency bar
            bar_data = [[self._create_efficiency_bar(m['ratio'])]]
            bar_table = Table(bar_data, colWidths=[400])
            elements.append(bar_table)
            elements.append(Spacer(1, 15))

        # Summary recommendation
        elements.append(Spacer(1, 20))
        elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#cccccc')))
        elements.append(Spacer(1, 10))

        total_time_lost = sum(m['time_lost'] for m in inefficient)
        elements.append(Paragraph(
            f"<b>Total time lost in inefficient movements: {total_time_lost:.2f} seconds</b>",
            self.styles['Inefficient']
        ))
        elements.append(Paragraph(
            "Addressing these inefficiencies could significantly improve overall cycle time.",
            self.styles['Normal']
        ))

        return elements

    def _create_efficiency_bar(self, ratio: float) -> Table:
        """Create a visual efficiency bar"""
        # Calculate bar widths
        max_width = 350
        target_width = max_width * 0.5  # 100% mark at middle

        if ratio <= 2.0:
            actual_width = min(max_width, max_width * (ratio / 2.0))
        else:
            actual_width = max_width

        # Determine color
        if ratio <= 1.0:
            bar_color = colors.HexColor('#28a745')
        elif ratio <= 1.5:
            bar_color = colors.HexColor('#ffc107')
        else:
            bar_color = colors.HexColor('#dc3545')

        # Create visual representation using table
        data = [[f"{ratio:.0%} of GSD time"]]
        bar = Table(data, colWidths=[actual_width])
        bar.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), bar_color),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))

        return bar


def generate_pdf_report(
    movements: List[AnalyzedMovement],
    video_info: Dict = None,
    output_path: str = None
) -> bytes:
    """
    Convenience function to generate PDF report

    Args:
        movements: List of analyzed movements
        video_info: Optional video metadata
        output_path: Optional path to save PDF

    Returns:
        PDF content as bytes
    """
    generator = GSDReportGenerator()
    return generator.generate_report(movements, video_info, output_path)
