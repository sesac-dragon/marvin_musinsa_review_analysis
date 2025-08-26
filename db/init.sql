-- Musinsa Review Analysis Database Schema
CREATE DATABASE IF NOT EXISTS review_analysis CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE review_analysis;

-- 1. 상품 정보 테이블
CREATE TABLE IF NOT EXISTS goods (
    goodsNo BIGINT PRIMARY KEY,
    goodsName VARCHAR(255) NOT NULL,
    goodsLinkUrl TEXT,
    thumbnail TEXT,
    displayGenderText VARCHAR(20),
    isSoldOut TINYINT(1) DEFAULT 0,
    normalPrice INT(11),
    price INT(11),
    saleRate INT(11),
    brand VARCHAR(100),
    brandName VARCHAR(100),
    brandLinkUrl TEXT,
    reviewCount INT(11) DEFAULT 0,
    reviewScore INT(11) DEFAULT 0,
    isPlusDelivery TINYINT(1) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    INDEX idx_brand (brand),
    INDEX idx_review_count (reviewCount),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. 리뷰 원본 데이터 테이블
CREATE TABLE IF NOT EXISTS reviews (
    reviewNo BIGINT PRIMARY KEY,
    goodsNo BIGINT NOT NULL,
    type VARCHAR(20),
    typeName VARCHAR(50),
    content MEDIUMTEXT,
    commentCount INT(11) DEFAULT 0,
    grade VARCHAR(8),
    goodsOption VARCHAR(255),
    likeCount INT(11) DEFAULT 0,
    createDate DATETIME,
    encryptedUserId VARCHAR(64),
    userNickName VARCHAR(100),
    userLevel INT(11),
    reviewSex VARCHAR(10),
    userWeight INT(11),
    userHeight INT(11),
    channelSource VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    images TEXT, -- JSON array of image URLs
    
    FOREIGN KEY (goodsNo) REFERENCES goods(goodsNo) ON DELETE CASCADE,
    INDEX idx_goodsNo_createDate (goodsNo, createDate),
    INDEX idx_createDate (createDate),
    INDEX idx_likeCount (likeCount),
    INDEX idx_grade (grade)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. AI 분석 결과 테이블
CREATE TABLE IF NOT EXISTS review_ai (
    reviewNo BIGINT PRIMARY KEY,
    goodsNo BIGINT NOT NULL,
    sentiment VARCHAR(8),
    aspects LONGTEXT, -- JSON format
    keywords LONGTEXT, -- JSON format
    pros TEXT,
    cons TEXT,
    analyzed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (reviewNo) REFERENCES reviews(reviewNo) ON DELETE CASCADE,
    FOREIGN KEY (goodsNo) REFERENCES goods(goodsNo) ON DELETE CASCADE,
    INDEX idx_goodsNo_sentiment (goodsNo, sentiment),
    INDEX idx_analyzed_at (analyzed_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. 키워드 정규화 테이블
CREATE TABLE IF NOT EXISTS review_keywords (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    goodsNo BIGINT NOT NULL,
    reviewNo BIGINT NOT NULL,
    keyword VARCHAR(64) NOT NULL,
    cnt INT(11) DEFAULT 1,
    
    FOREIGN KEY (goodsNo) REFERENCES goods(goodsNo) ON DELETE CASCADE,
    FOREIGN KEY (reviewNo) REFERENCES reviews(reviewNo) ON DELETE CASCADE,
    INDEX idx_goodsNo_keyword (goodsNo, keyword),
    INDEX idx_keyword_cnt (keyword, cnt)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. 리뷰 이미지 테이블
CREATE TABLE IF NOT EXISTS review_images (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    reviewNo BIGINT NOT NULL,
    imageUrl TEXT NOT NULL,
    altText TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (reviewNo) REFERENCES reviews(reviewNo) ON DELETE CASCADE,
    INDEX idx_reviewNo (reviewNo)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. 기간별 AI 요약 테이블
CREATE TABLE IF NOT EXISTS ai_goods_window_summary (
    goodsNo BIGINT NOT NULL,
    window_days INT NOT NULL,
    pros TEXT NOT NULL,
    cons TEXT NOT NULL,
    content_hash CHAR(64) DEFAULT NULL,
    updated_at DATETIME NOT NULL,
    
    PRIMARY KEY (goodsNo, window_days),
    FOREIGN KEY (goodsNo) REFERENCES goods(goodsNo) ON DELETE CASCADE,
    INDEX idx_updated_at (updated_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;