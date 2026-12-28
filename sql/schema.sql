-- TerraPulse database initialization (MySQL 8.0)
-- Structure only. Existing tables are not dropped or overwritten.
-- Intended for initial setup; not a migration script.

CREATE DATABASE IF NOT EXISTS `terrapulse_db`
  DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE `terrapulse_db`;

CREATE TABLE IF NOT EXISTS `districts` (
  `district_id` varchar(10) NOT NULL,
  `canonical_name` varchar(100) NOT NULL,
  `region` varchar(100) DEFAULT NULL,
  `lgd_code` int DEFAULT NULL,
  `census_2011_code` int DEFAULT NULL,
  `latitude_centroid` decimal(9,6) DEFAULT NULL,
  `longitude_centroid` decimal(9,6) DEFAULT NULL,
  `in_scope` tinyint(1) NOT NULL DEFAULT '1',
  PRIMARY KEY (`district_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `data_sources` (
  `source_id` varchar(50) NOT NULL,
  `source_name` varchar(255) NOT NULL,
  `domain` varchar(50) DEFAULT NULL,
  `access_type` varchar(50) DEFAULT NULL,
  `base_url` varchar(500) DEFAULT NULL,
  `licence` varchar(500) DEFAULT NULL,
  `temporal_start` date DEFAULT NULL,
  `temporal_end` date DEFAULT NULL,
  `last_verified_date` date DEFAULT NULL,
  `access_status` varchar(50) DEFAULT NULL,
  PRIMARY KEY (`source_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `crop_production` (
  `production_id` bigint NOT NULL AUTO_INCREMENT,
  `district_id` varchar(10) NOT NULL,
  `fiscal_year` varchar(7) NOT NULL,
  `season` varchar(30) NOT NULL,
  `commodity` varchar(100) NOT NULL,
  `area_ha` decimal(15,3) DEFAULT NULL,
  `production_value` decimal(18,3) DEFAULT NULL,
  `production_unit` varchar(50) DEFAULT NULL,
  `yield_kg_per_ha` decimal(15,3) DEFAULT NULL,
  `source_id` varchar(50) NOT NULL,
  `source_file` varchar(255) DEFAULT NULL,
  `retrieved_at_utc` datetime DEFAULT NULL,
  PRIMARY KEY (`production_id`),
  UNIQUE KEY `uq_crop_record` (`district_id`,`fiscal_year`,`season`,`commodity`),
  KEY `fk_crop_source` (`source_id`),
  KEY `idx_crop_year` (`fiscal_year`),
  KEY `idx_crop_commodity` (`commodity`),
  CONSTRAINT `fk_crop_district` FOREIGN KEY (`district_id`) REFERENCES `districts` (`district_id`),
  CONSTRAINT `fk_crop_source` FOREIGN KEY (`source_id`) REFERENCES `data_sources` (`source_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `market_prices` (
  `price_id` bigint NOT NULL AUTO_INCREMENT,
  `district_id` varchar(10) NOT NULL,
  `market_name` varchar(150) NOT NULL,
  `observation_date` date NOT NULL,
  `commodity` varchar(100) NOT NULL,
  `variety` varchar(150) DEFAULT NULL,
  `min_price` decimal(15,3) DEFAULT NULL,
  `modal_price` decimal(15,3) DEFAULT NULL,
  `max_price` decimal(15,3) DEFAULT NULL,
  `arrivals_qt` decimal(18,3) DEFAULT NULL,
  `price_unit` varchar(50) DEFAULT NULL,
  `aggregation_period` varchar(30) DEFAULT NULL,
  `source_id` varchar(50) NOT NULL,
  `source_file` varchar(255) DEFAULT NULL,
  `retrieved_at_utc` datetime DEFAULT NULL,
  PRIMARY KEY (`price_id`),
  UNIQUE KEY `uq_market_price_observation` (`district_id`,`market_name`,`observation_date`,`commodity`,`variety`),
  KEY `fk_market_source` (`source_id`),
  KEY `idx_market_date` (`observation_date`),
  KEY `idx_market_commodity` (`commodity`),
  KEY `idx_market_district_date` (`district_id`,`observation_date`),
  CONSTRAINT `fk_market_district` FOREIGN KEY (`district_id`) REFERENCES `districts` (`district_id`),
  CONSTRAINT `fk_market_source` FOREIGN KEY (`source_id`) REFERENCES `data_sources` (`source_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `weather_daily` (
  `district_id` varchar(10) NOT NULL,
  `observation_date` date NOT NULL,
  `source_id` varchar(50) NOT NULL,
  `data_type` varchar(50) NOT NULL,
  `latitude_queried` decimal(9,6) DEFAULT NULL,
  `longitude_queried` decimal(9,6) DEFAULT NULL,
  `t2m` decimal(7,3) DEFAULT NULL,
  `t2m_max` decimal(7,3) DEFAULT NULL,
  `t2m_min` decimal(7,3) DEFAULT NULL,
  `precipitation_mm` decimal(9,3) DEFAULT NULL,
  `relative_humidity_pct` decimal(6,3) DEFAULT NULL,
  `wind_speed_ms` decimal(7,3) DEFAULT NULL,
  `radiation_raw_mj_m2_day` decimal(10,4) DEFAULT NULL,
  `radiation_kwh_m2_day` decimal(10,4) DEFAULT NULL,
  `source_file` varchar(255) DEFAULT NULL,
  `retrieved_at_utc` datetime(6) DEFAULT NULL,
  PRIMARY KEY (`district_id`,`observation_date`),
  KEY `fk_weather_source` (`source_id`),
  KEY `idx_weather_date` (`observation_date`),
  CONSTRAINT `fk_weather_district` FOREIGN KEY (`district_id`) REFERENCES `districts` (`district_id`),
  CONSTRAINT `fk_weather_source` FOREIGN KEY (`source_id`) REFERENCES `data_sources` (`source_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

