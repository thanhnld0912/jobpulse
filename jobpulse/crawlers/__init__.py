from jobpulse.crawlers.arbeitnow import ArbeitnowCrawler
from jobpulse.crawlers.itviec import ITviecCrawler
from jobpulse.crawlers.remotive import RemotiveCrawler
from jobpulse.crawlers.topcv import TopCVCrawler
from jobpulse.crawlers.vietnamworks import VietnamWorksCrawler

# Thêm crawler mới vào đây
CRAWLERS = {crawler.name: crawler for crawler in (ArbeitnowCrawler, RemotiveCrawler, VietnamWorksCrawler, ITviecCrawler,
                                                  TopCVCrawler)}
