# 🚀 LongOrShort Trading API

Professional cryptocurrency trading system with real-time data processing, machine learning predictions, and advanced risk management.

## ✨ Features

### 🏗️ **Enterprise Architecture**
- **FastAPI** - High-performance async web framework
- **PostgreSQL + TimescaleDB** - Time-series optimized database
- **Redis** - High-speed caching and message queuing
- **WebSocket** - Real-time data streaming
- **Docker** - Containerized deployment

### 📊 **Real-Time Data Pipeline**
- Live market data from multiple exchanges (Binance, Coinbase)
- WebSocket streams for real-time price updates
- Advanced technical indicators computation
- Feature store for ML model inputs

### 🤖 **Machine Learning Integration**
- XGBoost and deep learning models
- Real-time prediction serving
- Model performance monitoring
- Automated retraining pipeline

### 🛡️ **Risk Management**
- Portfolio risk metrics (VaR, Sharpe ratio, Max drawdown)
- Position sizing based on model confidence
- Dynamic stop-loss and take-profit
- Real-time risk monitoring

### 📈 **Trading Features**
- Multi-strategy framework
- Automated trade execution
- Portfolio optimization
- Performance analytics
- Backtesting engine

## 🚀 Quick Start

### 1. Development Setup

```bash
# Clone repository
git clone <your-repo>
cd longorshort

# Install dependencies
pip install -r requirements.txt

# Create environment configuration
cp .env.example .env
# Edit .env with your configuration

# Start development server
python start_api.py
```

### 2. Docker Setup (Recommended)

```bash
# Start all services (API, PostgreSQL, Redis)
docker-compose up -d

# View logs
docker-compose logs -f api

# Stop services
docker-compose down
```

### 3. Production Setup

```bash
# Start with monitoring
docker-compose --profile monitoring up -d

# Scale API instances
docker-compose up -d --scale api=3
```

## 🌐 API Endpoints

### Health & Monitoring
- `GET /` - API welcome
- `GET /api/v1/health` - Basic health check
- `GET /api/v1/health/detailed` - Detailed system status
- `GET /api/v1/health/metrics` - System metrics

### Market Data
- `GET /api/v1/market/symbols` - Available symbols
- `GET /api/v1/market/ticker/{symbol}` - Real-time ticker
- `GET /api/v1/market/history/{symbol}` - Historical OHLCV data
- `GET /api/v1/market/features/{symbol}` - Technical indicators
- `POST /api/v1/market/subscribe` - Subscribe to real-time data

### Trading
- `GET /api/v1/trading/positions` - Current positions
- `GET /api/v1/trading/trades` - Trade history
- `POST /api/v1/trading/signal` - Generate trading signal

### Portfolio
- `GET /api/v1/portfolio` - Portfolio summary
- `GET /api/v1/portfolio/performance` - Performance history
- `GET /api/v1/portfolio/risk-metrics` - Risk analytics
- `GET /api/v1/portfolio/allocation` - Asset allocation

### WebSocket Streams
- `ws://localhost:8000/ws/market-data/{symbol}` - Real-time market data
- `ws://localhost:8000/ws/trading-signals` - Trading signals

## 📊 Dashboard Access

- **API Documentation**: http://localhost:8000/docs
- **Health Dashboard**: http://localhost:8000/api/v1/health/detailed
- **Grafana Monitoring**: http://localhost:3000 (admin/admin123)
- **Prometheus Metrics**: http://localhost:9090

## 🔧 Configuration

### Environment Variables

```bash
# Application
DEBUG=false
ENVIRONMENT=production
HOST=0.0.0.0
PORT=8000

# Database
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_USER=longorshort
POSTGRES_PASSWORD=your-password
POSTGRES_DB=longorshort_db

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379

# Exchange APIs
BINANCE_API_KEY=your-api-key
BINANCE_SECRET_KEY=your-secret-key
BINANCE_TESTNET=true

# Security
SECRET_KEY=your-secret-key
```

### Trading Configuration

```python
# Risk Management
max_position_size: 0.1          # 10% max position
max_daily_loss: 0.05           # 5% daily loss limit
stop_loss_percentage: 0.02     # 2% stop loss
take_profit_percentage: 0.05   # 5% take profit

# Model Parameters
model_confidence_threshold: 0.6 # 60% min confidence
feature_update_interval: 60     # 60 seconds
model_retraining_hours: 24      # 24 hours
```

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Client Apps   │    │   Load Balancer │    │   Monitoring    │
│  (Web, Mobile)  │    │     (Nginx)     │    │ (Grafana/Prom)  │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         └───────────────────────┼───────────────────────┘
                                 │
              ┌─────────────────────────────────────┐
              │         FastAPI Gateway            │
              │   (Authentication, Rate Limiting)   │
              └─────────────────────────────────────┘
                                 │
    ┌────────────────────────────┼────────────────────────────┐
    │                            │                            │
┌─────────┐            ┌─────────────────┐            ┌─────────┐
│ Market  │            │ Trading Service │            │Portfolio│
│ Data    │◄──────────►│                │◄──────────►│ Service │
│ Service │            │  • ML Models    │            │ Service │
└─────────┘            │  • Risk Mgmt    │            └─────────┘
    │                  │  • Execution    │                 │
    │                  └─────────────────┘                 │
    │                            │                         │
    └────────────────────────────┼─────────────────────────┘
                                 │
              ┌─────────────────────────────────────┐
              │         Data Layer                 │
              │                                   │
              │  ┌─────────────┐  ┌─────────────┐  │
              │  │ PostgreSQL  │  │    Redis    │  │
              │  │(TimescaleDB)│  │   (Cache)   │  │
              │  └─────────────┘  └─────────────┘  │
              └─────────────────────────────────────┘
```

## 🧪 Testing

```bash
# Run tests
pytest tests/

# Test API endpoints
curl http://localhost:8000/api/v1/health
curl http://localhost:8000/api/v1/market/ticker/BTCUSDT

# Test WebSocket
wscat -c ws://localhost:8000/ws/market-data/BTCUSDT
```

## 📈 Performance

### Benchmarks
- **API Latency**: < 10ms for cached data
- **WebSocket Throughput**: 10,000+ messages/second
- **Database**: 100,000+ inserts/second (TimescaleDB)
- **Memory Usage**: < 512MB per API instance

### Scaling
- **Horizontal**: Multiple API instances behind load balancer
- **Database**: Read replicas, connection pooling
- **Cache**: Redis cluster for high availability
- **Monitoring**: Real-time metrics and alerting

## 🔒 Security

- **Authentication**: JWT tokens, API keys
- **Authorization**: Role-based access control
- **Rate Limiting**: Per-IP and per-user limits
- **Data Encryption**: TLS in transit, encryption at rest
- **Audit Logging**: Complete audit trail
- **Security Headers**: OWASP best practices

## 📚 Development

### Project Structure
```
longorshort/
├── app/                    # Application code
│   ├── api/               # API routes and schemas
│   ├── database/          # Database connections
│   ├── services/          # Business logic services
│   ├── middleware/        # Security and logging middleware
│   ├── config/            # Configuration management
│   └── utils/             # Utility functions
├── src/                   # Original ML pipeline
├── data/                  # Data storage
├── models/                # ML model storage
├── scripts/               # Database and deployment scripts
├── monitoring/            # Grafana dashboards
├── tests/                 # Test suite
└── docs/                  # Documentation
```

### Code Quality
- **Type Hints**: Full type annotation
- **Linting**: Black, isort, flake8
- **Testing**: pytest, coverage
- **Documentation**: Automated API docs
- **CI/CD**: GitHub Actions

## 🚀 Deployment

### Docker Production
```bash
# Production build
docker build -t longorshort-api:latest .

# Deploy to registry
docker push your-registry/longorshort-api:latest

# Run in production
docker-compose -f docker-compose.prod.yml up -d
```

### Kubernetes
```yaml
# See kubernetes/ directory for manifests
kubectl apply -f kubernetes/
```

## 📊 Monitoring & Observability

### Metrics
- Application metrics (Prometheus)
- Business metrics (trades, PnL, positions)
- Infrastructure metrics (CPU, memory, disk)
- Custom alerts and notifications

### Logging
- Structured JSON logging
- Centralized log aggregation
- Error tracking and alerting
- Performance monitoring

## 🤝 Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🆘 Support

- **Documentation**: `/docs` endpoint
- **Health Check**: `/api/v1/health/detailed`
- **Logs**: `docker-compose logs -f api`
- **Issues**: GitHub Issues
- **Discord**: [Your Discord Link]

---

**Built with ❤️ by the LongOrShort Team**

*Professional cryptocurrency trading system for institutional and retail traders.*
