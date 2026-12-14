
from typing import Dict, List, Optional
from datetime import datetime
import json


class DashboardComponent:
    """Base class for dashboard components"""

    def render(self) -> str:
        """Render component as HTML"""
        raise NotImplementedError


class TemperatureGaugeComponent(DashboardComponent):
    """Temperature gauge visualization"""

    def __init__(
        self,
        current_temp: float,
        target_temp: float,
        min_temp: float = 0,
        max_temp: float = 30
    ):
        self.current_temp = current_temp
        self.target_temp = target_temp
        self.min_temp = min_temp
        self.max_temp = max_temp

    def render(self) -> str:
        """Render temperature gauge"""
        percentage = ((self.current_temp - self.min_temp) /
                     (self.max_temp - self.min_temp)) * 100
        percentage = max(0, min(100, percentage))

        # Determine color based on proximity to target
        error = abs(self.current_temp - self.target_temp)
        if error < 0.5:
            color = "#22c55e"  # Green
        elif error < 1.5:
            color = "#eab308"  # Yellow
        else:
            color = "#ef4444"  # Red

        html = f"""
        <div class="gauge-container">
            <div class="gauge" style="background: conic-gradient(
                {color} 0deg,
                {color} {percentage * 3.6}deg,
                #e5e7eb {percentage * 3.6}deg,
                #e5e7eb 360deg
            )">
                <div class="gauge-inner">
                    <div class="gauge-text">
                        <div class="current-temp">{self.current_temp:.1f}°C</div>
                        <div class="target-label">Target: {self.target_temp:.1f}°C</div>
                    </div>
                </div>
            </div>
            <style>
                .gauge-container {{
                    display: flex;
                    justify-content: center;
                    padding: 20px;
                }}
                .gauge {{
                    width: 150px;
                    height: 150px;
                    border-radius: 50%;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    box-shadow: 0 2px 8px rgba(0,0,0,0.1);
                }}
                .gauge-inner {{
                    width: 140px;
                    height: 140px;
                    background: white;
                    border-radius: 50%;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                }}
                .gauge-text {{
                    text-align: center;
                }}
                .current-temp {{
                    font-size: 28px;
                    font-weight: bold;
                    color: #1f2937;
                }}
                .target-label {{
                    font-size: 12px;
                    color: #6b7280;
                    margin-top: 4px;
                }}
            </style>
        </div>
        """
        return html


class SensorStatusComponent(DashboardComponent):
    """Sensor status indicator"""

    def __init__(
        self,
        sensor_name: str,
        value: float,
        unit: str,
        status: str = "normal",  # normal, warning, critical
        min_val: float = None,
        max_val: float = None
    ):
        self.sensor_name = sensor_name
        self.value = value
        self.unit = unit
        self.status = status
        self.min_val = min_val
        self.max_val = max_val

    def render(self) -> str:
        """Render sensor status card"""
        status_colors = {
            "normal": "#22c55e",
            "warning": "#eab308",
            "critical": "#ef4444",
        }
        status_color = status_colors.get(self.status, "#9ca3af")

        html = f"""
        <div class="sensor-card" style="border-left: 4px solid {status_color};">
            <div class="sensor-header">
                <span class="sensor-name">{self.sensor_name}</span>
                <span class="sensor-status" style="color: {status_color};">●</span>
            </div>
            <div class="sensor-value">{self.value:.2f} {self.unit}</div>
            {f'<div class="sensor-range">{self.min_val:.1f} - {self.max_val:.1f} {self.unit}</div>' if self.min_val is not None else ''}
            <style>
                .sensor-card {{
                    background: white;
                    padding: 16px;
                    border-radius: 8px;
                    box-shadow: 0 1px 3px rgba(0,0,0,0.1);
                    margin: 8px;
                }}
                .sensor-header {{
                    display: flex;
                    justify-content: space-between;
                    margin-bottom: 8px;
                }}
                .sensor-name {{
                    font-weight: 500;
                    color: #374151;
                }}
                .sensor-value {{
                    font-size: 24px;
                    font-weight: bold;
                    color: #1f2937;
                    margin: 8px 0;
                }}
                .sensor-range {{
                    font-size: 12px;
                    color: #9ca3af;
                }}
            </style>
        </div>
        """
        return html


class TrendChartComponent(DashboardComponent):
    """Trend chart for time-series data"""

    def __init__(
        self,
        title: str,
        data_points: List[float],
        timestamps: List[str],
        color: str = "#3b82f6"
    ):
        self.title = title
        self.data_points = data_points
        self.timestamps = timestamps
        self.color = color

    def render(self) -> str:
        """Render trend chart"""
        if not self.data_points:
            return "<div>No data available</div>"

        # Simple ASCII chart representation
        max_val = max(self.data_points)
        min_val = min(self.data_points)
        range_val = max_val - min_val if max_val != min_val else 1

        # Normalize to 0-10 range for display
        normalized = [(p - min_val) / range_val * 10 for p in self.data_points]

        html = f"""
        <div class="chart-container">
            <h3>{self.title}</h3>
            <div class="chart">
                <svg width="100%" height="200" viewBox="0 0 {len(self.data_points) * 10} 200">
                    <polyline points="{' '.join([f'{i*10},{200-n*20}' for i, n in enumerate(normalized)])}"
                              fill="none" stroke="{self.color}" stroke-width="2"/>
                </svg>
            </div>
            <div class="chart-range">
                <span>Min: {min_val:.2f}</span>
                <span>Max: {max_val:.2f}</span>
                <span>Avg: {sum(self.data_points)/len(self.data_points):.2f}</span>
            </div>
            <style>
                .chart-container {{
                    background: white;
                    padding: 16px;
                    border-radius: 8px;
                    margin: 16px;
                    box-shadow: 0 1px 3px rgba(0,0,0,0.1);
                }}
                .chart {{
                    margin: 16px 0;
                    overflow-x: auto;
                }}
                .chart-range {{
                    display: flex;
                    justify-content: space-around;
                    font-size: 12px;
                    color: #6b7280;
                    margin-top: 8px;
                }}
            </style>
        </div>
        """
        return html


class ControlStatusComponent(DashboardComponent):
    """Current control system status"""

    def __init__(
        self,
        pwm_duty: float,
        controller_mode: str,
        health_status: str,
        optimization_iteration: int
    ):
        self.pwm_duty = pwm_duty
        self.controller_mode = controller_mode
        self.health_status = health_status
        self.optimization_iteration = optimization_iteration

    def render(self) -> str:
        """Render control status"""
        health_colors = {
            "healthy": "#22c55e",
            "degraded": "#eab308",
            "warning": "#f97316",
            "critical": "#ef4444",
        }
        health_color = health_colors.get(self.health_status, "#9ca3af")

        html = f"""
        <div class="control-panel">
            <div class="control-row">
                <div class="control-item">
                    <label>PWM Duty Cycle</label>
                    <div class="pwm-bar">
                        <div class="pwm-fill" style="width: {self.pwm_duty}%;"></div>
                    </div>
                    <span class="pwm-value">{self.pwm_duty:.1f}%</span>
                </div>
            </div>
            <div class="control-row">
                <div class="control-item">
                    <label>Controller Mode</label>
                    <div class="control-value">{self.controller_mode}</div>
                </div>
                <div class="control-item">
                    <label>System Health</label>
                    <div class="control-value" style="color: {health_color};">
                        {self.health_status.upper()}
                    </div>
                </div>
            </div>
            <div class="control-row">
                <div class="control-item">
                    <label>Optimization Iteration</label>
                    <div class="control-value">{self.optimization_iteration}</div>
                </div>
            </div>
            <style>
                .control-panel {{
                    background: white;
                    padding: 20px;
                    border-radius: 8px;
                    margin: 16px;
                    box-shadow: 0 1px 3px rgba(0,0,0,0.1);
                }}
                .control-row {{
                    display: flex;
                    gap: 20px;
                    margin: 12px 0;
                }}
                .control-item {{
                    flex: 1;
                }}
                .control-item label {{
                    display: block;
                    font-size: 12px;
                    font-weight: 600;
                    color: #6b7280;
                    margin-bottom: 6px;
                }}
                .pwm-bar {{
                    background: #e5e7eb;
                    height: 24px;
                    border-radius: 4px;
                    overflow: hidden;
                    position: relative;
                }}
                .pwm-fill {{
                    height: 100%;
                    background: linear-gradient(90deg, #3b82f6, #06b6d4);
                    transition: width 0.3s ease;
                }}
                .pwm-value {{
                    display: block;
                    text-align: center;
                    margin-top: 4px;
                    font-weight: 600;
                    color: #1f2937;
                }}
                .control-value {{
                    font-size: 18px;
                    font-weight: 600;
                    color: #1f2937;
                }}
            </style>
        </div>
        """
        return html


class AlertComponent(DashboardComponent):
    """Alert/notification display"""

    def __init__(self, title: str, message: str, level: str = "info"):
        self.title = title
        self.message = message
        self.level = level  # info, warning, critical

    def render(self) -> str:
        """Render alert"""
        level_colors = {
            "info": "#3b82f6",
            "warning": "#eab308",
            "critical": "#ef4444",
        }
        level_color = level_colors.get(self.level, "#9ca3af")

        html = f"""
        <div class="alert" style="border-left: 4px solid {level_color};">
            <div class="alert-title">{self.title}</div>
            <div class="alert-message">{self.message}</div>
            <style>
                .alert {{
                    background: #f9fafb;
                    padding: 12px 16px;
                    border-radius: 6px;
                    margin: 8px 0;
                }}
                .alert-title {{
                    font-weight: 600;
                    color: #1f2937;
                    margin-bottom: 4px;
                }}
                .alert-message {{
                    font-size: 14px;
                    color: #4b5563;
                }}
            </style>
        </div>
        """
        return html


class DashboardPage:
    """Complete dashboard page"""

    def __init__(self):
        self.components: List[DashboardComponent] = []

    def add_component(self, component: DashboardComponent):
        """Add component to dashboard"""
        self.components.append(component)

    def render_html(self) -> str:
        """Render complete HTML page"""
        components_html = "\n".join([c.render() for c in self.components])

        html = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Smart Cold Storage Dashboard</title>
            <style>
                * {{
                    margin: 0;
                    padding: 0;
                    box-sizing: border-box;
                }}
                body {{
                    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
                    background: linear-gradient(135deg, #f3f4f6 0%, #e5e7eb 100%);
                    min-height: 100vh;
                    padding: 20px;
                }}
                .dashboard {{
                    max-width: 1200px;
                    margin: 0 auto;
                }}
                .header {{
                    background: white;
                    padding: 24px;
                    border-radius: 12px;
                    box-shadow: 0 2px 8px rgba(0,0,0,0.1);
                    margin-bottom: 24px;
                }}
                .header h1 {{
                    color: #1f2937;
                    font-size: 32px;
                    margin-bottom: 8px;
                }}
                .header p {{
                    color: #6b7280;
                }}
                .grid {{
                    display: grid;
                    grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
                    gap: 16px;
                }}
            </style>
        </head>
        <body>
            <div class="dashboard">
                <div class="header">
                    <h1>Smart Cold Storage System</h1>
                    <p>Real-time Temperature Control & Monitoring</p>
                </div>
                <div class="grid">
                    {components_html}
                </div>
            </div>
            <script>
                // Auto-refresh dashboard every 5 seconds
                setInterval(function() {{
                    location.reload();
                }}, 5000);
            </script>
        </body>
        </html>
        """
        return html


if __name__ == "__main__":
    # Test dashboard
    page = DashboardPage()
    page.add_component(TemperatureGaugeComponent(5.2, 4.0))
    page.add_component(SensorStatusComponent("Humidity", 65.5, "%", "normal", 30, 80))
    page.add_component(SensorStatusComponent("Current", 2.3, "A", "normal", 0, 5))
    page.add_component(ControlStatusComponent(65.0, "Hybrid SRG+NC", "healthy", 1250))

    print(page.render_html())
