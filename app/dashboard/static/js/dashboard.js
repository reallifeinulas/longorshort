/**
 * LongOrShort Trading Dashboard
 * Real-time monitoring interface
 */

class TradingDashboard {
    constructor() {
        this.charts = {};
        this.wsConnection = null;
        this.updateInterval = null;
        this.isConnected = false;
        
        this.init();
    }
    
    async init() {
        console.log('🚀 Initializing Trading Dashboard...');
        
        // Initialize charts
        this.initializeCharts();
        
        // Start data updates
        this.startDataUpdates();
        
        // Setup WebSocket connection
        this.setupWebSocket();
        
        // Setup event listeners
        this.setupEventListeners();
        
        console.log('✅ Dashboard initialized successfully');
    }
    
    initializeCharts() {
        // System Metrics Chart
        const systemCtx = document.getElementById('systemMetricsChart');
        if (systemCtx) {
            this.charts.systemMetrics = new Chart(systemCtx, {
                type: 'line',
                data: {
                    labels: [],
                    datasets: [
                        {
                            label: 'CPU Usage (%)',
                            data: [],
                            borderColor: '#ef4444',
                            backgroundColor: 'rgba(239, 68, 68, 0.1)',
                            tension: 0.4
                        },
                        {
                            label: 'Memory Usage (%)',
                            data: [],
                            borderColor: '#3b82f6',
                            backgroundColor: 'rgba(59, 130, 246, 0.1)',
                            tension: 0.4
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { position: 'top' }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            max: 100,
                            grid: { color: '#374151' }
                        },
                        x: {
                            grid: { color: '#374151' }
                        }
                    }
                }
            });
        }
        
        // API Performance Chart
        const apiCtx = document.getElementById('apiPerformanceChart');
        if (apiCtx) {
            this.charts.apiPerformance = new Chart(apiCtx, {
                type: 'line',
                data: {
                    labels: [],
                    datasets: [
                        {
                            label: 'Response Time (ms)',
                            data: [],
                            borderColor: '#10b981',
                            backgroundColor: 'rgba(16, 185, 129, 0.1)',
                            tension: 0.4,
                            yAxisID: 'y'
                        },
                        {
                            label: 'Requests/min',
                            data: [],
                            borderColor: '#f59e0b',
                            backgroundColor: 'rgba(245, 158, 11, 0.1)',
                            tension: 0.4,
                            yAxisID: 'y1'
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    interaction: { mode: 'index', intersect: false },
                    plugins: {
                        legend: { position: 'top' }
                    },
                    scales: {
                        y: {
                            type: 'linear',
                            display: true,
                            position: 'left',
                            grid: { color: '#374151' }
                        },
                        y1: {
                            type: 'linear',
                            display: true,
                            position: 'right',
                            grid: { drawOnChartArea: false }
                        },
                        x: {
                            grid: { color: '#374151' }
                        }
                    }
                }
            });
        }
        
        // Trading P&L Chart
        const tradingCtx = document.getElementById('tradingChart');
        if (tradingCtx) {
            this.charts.trading = new Chart(tradingCtx, {
                type: 'line',
                data: {
                    labels: [],
                    datasets: [
                        {
                            label: 'Portfolio Value',
                            data: [],
                            borderColor: '#8b5cf6',
                            backgroundColor: 'rgba(139, 92, 246, 0.1)',
                            tension: 0.4,
                            fill: true
                        },
                        {
                            label: 'Daily P&L',
                            data: [],
                            borderColor: '#06b6d4',
                            backgroundColor: 'rgba(6, 182, 212, 0.1)',
                            tension: 0.4
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { position: 'top' }
                    },
                    scales: {
                        y: {
                            grid: { color: '#374151' }
                        },
                        x: {
                            grid: { color: '#374151' }
                        }
                    }
                }
            });
        }
    }
    
    async startDataUpdates() {
        // Initial data load
        await this.updateAllData();
        
        // Set up periodic updates
        this.updateInterval = setInterval(() => {
            this.updateAllData();
        }, 5000); // Update every 5 seconds
    }
    
    async updateAllData() {
        try {
            // Update system metrics
            await this.updateSystemMetrics();
            
            // Update API metrics
            await this.updateApiMetrics();
            
            // Update health status
            await this.updateHealthStatus();
            
            // Update business metrics
            await this.updateBusinessMetrics();
            
            // Update performance overview
            await this.updatePerformanceOverview();
            
            // Update last refresh time
            this.updateLastRefresh();
            
        } catch (error) {
            console.error('❌ Error updating dashboard data:', error);
            this.showError('Failed to update dashboard data');
        }
    }
    
    async updateSystemMetrics() {
        try {
            const response = await fetch('/api/v1/monitoring/metrics/system');
            const data = await response.json();
            
            if (data.status === 'success') {
                const metrics = data.system_metrics;
                
                // Update display values
                this.updateElement('cpu-usage', `${metrics.cpu_usage_percent?.toFixed(1) || 0}%`);
                this.updateElement('memory-usage', `${metrics.memory_usage_percent?.toFixed(1) || 0}%`);
                this.updateElement('disk-usage', `${metrics.disk_usage_percent?.toFixed(1) || 0}%`);
                this.updateElement('memory-available', `${(metrics.memory_available_mb / 1024)?.toFixed(1) || 0} GB`);
                this.updateElement('disk-free', `${metrics.disk_free_gb?.toFixed(1) || 0} GB`);
                this.updateElement('uptime', await this.getFormattedUptime());
                
                // Update chart
                if (this.charts.systemMetrics) {
                    const now = new Date().toLocaleTimeString();
                    this.addChartData(this.charts.systemMetrics, now, [
                        metrics.cpu_usage_percent || 0,
                        metrics.memory_usage_percent || 0
                    ]);
                }
                
                // Update status colors
                this.updateMetricStatus('cpu-usage', metrics.cpu_usage_percent, 80, 90);
                this.updateMetricStatus('memory-usage', metrics.memory_usage_percent, 85, 95);
                this.updateMetricStatus('disk-usage', metrics.disk_usage_percent, 90, 95);
            }
        } catch (error) {
            console.error('Error updating system metrics:', error);
        }
    }
    
    async updateApiMetrics() {
        try {
            const response = await fetch('/api/v1/monitoring/metrics/api');
            const data = await response.json();
            
            if (data.status === 'success') {
                const metrics = data.api_metrics;
                
                // Update display values
                this.updateElement('total-requests', metrics.total_requests || 0);
                this.updateElement('total-errors', metrics.total_errors || 0);
                this.updateElement('error-rate', `${metrics.error_rate?.toFixed(2) || 0}%`);
                
                const responseStats = metrics.response_times || {};
                this.updateElement('avg-response-time', `${responseStats.avg?.toFixed(0) || 0} ms`);
                this.updateElement('p95-response-time', `${responseStats.p95?.toFixed(0) || 0} ms`);
                
                // Update chart
                if (this.charts.apiPerformance) {
                    const now = new Date().toLocaleTimeString();
                    // Calculate requests per minute (approximate)
                    const requestsPerMin = (metrics.total_requests || 0) > 0 ? 
                        Math.round((metrics.total_requests || 0) / 5) : 0; // Rough estimate
                    
                    this.addChartData(this.charts.apiPerformance, now, [
                        responseStats.avg || 0,
                        requestsPerMin
                    ]);
                }
                
                // Update status colors
                this.updateMetricStatus('error-rate', metrics.error_rate, 5, 10);
                this.updateMetricStatus('avg-response-time', responseStats.avg, 1000, 2000);
            }
        } catch (error) {
            console.error('Error updating API metrics:', error);
        }
    }
    
    async updateHealthStatus() {
        try {
            const response = await fetch('/api/v1/monitoring/health');
            const data = await response.json();
            
            if (data.status === 'success') {
                const health = data.health;
                
                // Update overall health status
                const statusBadge = document.getElementById('health-status');
                if (statusBadge) {
                    statusBadge.className = `status-badge status-${health.status}`;
                    statusBadge.innerHTML = `
                        <span class="status-indicator"></span>
                        ${health.status.toUpperCase()}
                    `;
                }
                
                // Update health summary
                if (health.summary) {
                    this.updateElement('healthy-checks', health.summary.healthy || 0);
                    this.updateElement('degraded-checks', health.summary.degraded || 0);
                    this.updateElement('unhealthy-checks', health.summary.unhealthy || 0);
                }
            }
        } catch (error) {
            console.error('Error updating health status:', error);
        }
    }
    
    async updateBusinessMetrics() {
        try {
            const response = await fetch('/api/v1/monitoring/business-metrics');
            const data = await response.json();
            
            if (data.status === 'success') {
                const metrics = data.business_metrics;
                
                // Trading metrics
                if (metrics.trading) {
                    this.updateElement('total-trades', metrics.trading.total_trades || 0);
                    this.updateElement('daily-pnl', `$${metrics.trading.daily_pnl?.toFixed(2) || '0.00'}`);
                    this.updateElement('daily-pnl-percent', `${metrics.trading.daily_pnl_percent?.toFixed(2) || 0}%`);
                    this.updateElement('portfolio-value', `$${metrics.trading.portfolio_value?.toFixed(2) || '0.00'}`);
                    
                    // Update P&L status color
                    const dailyPnlPercent = metrics.trading.daily_pnl_percent || 0;
                    const pnlElement = document.getElementById('daily-pnl-percent');
                    if (pnlElement) {
                        pnlElement.className = dailyPnlPercent >= 0 ? 'text-success' : 'text-danger';
                    }
                }
                
                // ML metrics
                if (metrics.ml_models) {
                    this.updateElement('total-predictions', metrics.ml_models.total_predictions || 0);
                    this.updateElement('model-accuracy', `${(metrics.ml_models.model_accuracy * 100)?.toFixed(1) || 0}%`);
                    this.updateElement('avg-confidence', `${(metrics.ml_models.avg_prediction_confidence * 100)?.toFixed(1) || 0}%`);
                }
            }
        } catch (error) {
            console.error('Error updating business metrics:', error);
        }
    }
    
    async updatePerformanceOverview() {
        try {
            const response = await fetch('/api/v1/monitoring/performance');
            const data = await response.json();
            
            if (data.status === 'success') {
                const overview = data.performance_overview;
                
                // Update performance score
                const scoreElement = document.getElementById('performance-score');
                const scoreCircle = document.querySelector('.score-circle');
                
                if (scoreElement && scoreCircle) {
                    const score = overview.performance_score || 0;
                    scoreElement.textContent = score;
                    
                    // Update circle progress
                    const degrees = (score / 100) * 360;
                    scoreCircle.style.setProperty('--score-deg', `${degrees}deg`);
                    
                    // Update color based on score
                    let color = '#dc2626'; // red
                    if (score >= 80) color = '#059669'; // green
                    else if (score >= 60) color = '#d97706'; // orange
                    
                    scoreCircle.style.background = 
                        `conic-gradient(${color} 0deg, ${color} ${degrees}deg, #4b5563 ${degrees}deg)`;
                }
            }
        } catch (error) {
            console.error('Error updating performance overview:', error);
        }
    }
    
    async getFormattedUptime() {
        try {
            const response = await fetch('/api/v1/monitoring/uptime');
            const data = await response.json();
            
            if (data.status === 'success') {
                return data.uptime.human_readable || '0d 0h 0m';
            }
        } catch (error) {
            console.error('Error getting uptime:', error);
        }
        return '0d 0h 0m';
    }
    
    updateElement(id, value) {
        const element = document.getElementById(id);
        if (element) {
            element.textContent = value;
        }
    }
    
    updateMetricStatus(elementId, value, warningThreshold, dangerThreshold) {
        const element = document.getElementById(elementId);
        if (element && typeof value === 'number') {
            element.className = '';
            if (value >= dangerThreshold) {
                element.classList.add('text-danger');
            } else if (value >= warningThreshold) {
                element.classList.add('text-warning');
            } else {
                element.classList.add('text-success');
            }
        }
    }
    
    addChartData(chart, label, data) {
        if (!chart || !chart.data) return;
        
        chart.data.labels.push(label);
        
        data.forEach((value, index) => {
            if (chart.data.datasets[index]) {
                chart.data.datasets[index].data.push(value);
            }
        });
        
        // Keep only last 20 data points
        if (chart.data.labels.length > 20) {
            chart.data.labels.shift();
            chart.data.datasets.forEach(dataset => {
                dataset.data.shift();
            });
        }
        
        chart.update('none'); // Update without animation for better performance
    }
    
    updateLastRefresh() {
        const element = document.getElementById('last-refresh');
        if (element) {
            element.textContent = new Date().toLocaleTimeString();
        }
    }
    
    setupWebSocket() {
        // WebSocket setup for real-time updates
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/ws/monitoring`;
        
        try {
            this.wsConnection = new WebSocket(wsUrl);
            
            this.wsConnection.onopen = () => {
                console.log('✅ WebSocket connected');
                this.isConnected = true;
                this.updateConnectionStatus(true);
            };
            
            this.wsConnection.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    this.handleWebSocketMessage(data);
                } catch (error) {
                    console.error('Error parsing WebSocket message:', error);
                }
            };
            
            this.wsConnection.onclose = () => {
                console.log('❌ WebSocket disconnected');
                this.isConnected = false;
                this.updateConnectionStatus(false);
                
                // Attempt to reconnect after 5 seconds
                setTimeout(() => this.setupWebSocket(), 5000);
            };
            
            this.wsConnection.onerror = (error) => {
                console.error('WebSocket error:', error);
            };
            
        } catch (error) {
            console.error('Failed to setup WebSocket:', error);
        }
    }
    
    handleWebSocketMessage(data) {
        switch (data.type) {
            case 'metrics_update':
                // Handle real-time metrics update
                break;
            case 'alert':
                this.showAlert(data.alert);
                break;
            case 'health_change':
                this.updateHealthStatus();
                break;
        }
    }
    
    updateConnectionStatus(connected) {
        const indicator = document.querySelector('.live-indicator');
        if (indicator) {
            indicator.style.display = connected ? 'flex' : 'none';
        }
    }
    
    setupEventListeners() {
        // Refresh button
        const refreshBtn = document.getElementById('refresh-btn');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => {
                this.updateAllData();
            });
        }
        
        // Configuration buttons (if any)
        document.querySelectorAll('[data-action]').forEach(button => {
            button.addEventListener('click', (e) => {
                const action = e.target.dataset.action;
                this.handleAction(action, e.target);
            });
        });
    }
    
    async handleAction(action, element) {
        switch (action) {
            case 'switch-profile':
                const profile = element.dataset.profile;
                await this.switchTradingProfile(profile);
                break;
            case 'toggle-feature':
                const feature = element.dataset.feature;
                await this.toggleFeature(feature);
                break;
        }
    }
    
    async switchTradingProfile(profile) {
        try {
            const response = await fetch(`/api/v1/config/profiles/trading/${profile}/switch`, {
                method: 'PUT'
            });
            
            if (response.ok) {
                this.showSuccess(`Switched to ${profile} profile`);
                await this.updateAllData();
            } else {
                this.showError('Failed to switch profile');
            }
        } catch (error) {
            console.error('Error switching profile:', error);
            this.showError('Failed to switch profile');
        }
    }
    
    showAlert(alert) {
        // Create alert element
        const alertDiv = document.createElement('div');
        alertDiv.className = `alert alert-${alert.level}`;
        alertDiv.innerHTML = `
            <span>${alert.message}</span>
            <button onclick="this.parentElement.remove()">&times;</button>
        `;
        
        // Add to alerts container
        const alertsContainer = document.getElementById('alerts-container');
        if (alertsContainer) {
            alertsContainer.appendChild(alertDiv);
            
            // Auto-remove after 10 seconds
            setTimeout(() => {
                if (alertDiv.parentElement) {
                    alertDiv.remove();
                }
            }, 10000);
        }
    }
    
    showSuccess(message) {
        this.showAlert({ level: 'success', message });
    }
    
    showError(message) {
        this.showAlert({ level: 'danger', message });
    }
    
    destroy() {
        // Cleanup
        if (this.updateInterval) {
            clearInterval(this.updateInterval);
        }
        
        if (this.wsConnection) {
            this.wsConnection.close();
        }
        
        // Destroy charts
        Object.values(this.charts).forEach(chart => {
            if (chart && typeof chart.destroy === 'function') {
                chart.destroy();
            }
        });
    }
}

// Initialize dashboard when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.dashboard = new TradingDashboard();
});

// Cleanup on page unload
window.addEventListener('beforeunload', () => {
    if (window.dashboard) {
        window.dashboard.destroy();
    }
});
