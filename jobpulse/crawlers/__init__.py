from jobpulse.crawlers.arbeitnow import ArbeitnowCrawler
from jobpulse.crawlers.himalayas import HimalayasCrawler
from jobpulse.crawlers.hnhiring import HNHiringCrawler
from jobpulse.crawlers.itviec import ITviecCrawler
from jobpulse.crawlers.jobicy import JobicyCrawler
from jobpulse.crawlers.jobtech import JobTechCrawler
from jobpulse.crawlers.mycareersfuture import MyCareersFutureCrawler
from jobpulse.crawlers.remoteok import RemoteOKCrawler
from jobpulse.crawlers.remotive import RemotiveCrawler
from jobpulse.crawlers.topcv import TopCVCrawler
from jobpulse.crawlers.vietnamworks import VietnamWorksCrawler

# Thêm crawler mới vào đây
CRAWLERS = {crawler.name: crawler for crawler in (
    # Việt Nam
    VietnamWorksCrawler, ITviecCrawler, TopCVCrawler,
    # Nước ngoài
    ArbeitnowCrawler, RemotiveCrawler, RemoteOKCrawler, JobicyCrawler, HimalayasCrawler,
    JobTechCrawler, MyCareersFutureCrawler, HNHiringCrawler,
)}
