from jobpulse.crawlers.arbeitnow import ArbeitnowCrawler
from jobpulse.crawlers.himalayas import HimalayasCrawler
from jobpulse.crawlers.hnhiring import HNHiringCrawler
from jobpulse.crawlers.jobicy import JobicyCrawler
from jobpulse.crawlers.jobtech import JobTechCrawler
from jobpulse.crawlers.mycareersfuture import MyCareersFutureCrawler
from jobpulse.crawlers.remoteok import RemoteOKCrawler
from jobpulse.crawlers.remotive import RemotiveCrawler
from jobpulse.crawlers.saramin import SaraminCrawler
from jobpulse.crawlers.vietnamworks import VietnamWorksCrawler

# Thêm crawler mới vào đây. Không có ITviec, TopCV: hai trang này trả 403 (chặn bot), theo quy định thì bỏ.
CRAWLERS = {crawler.name: crawler for crawler in (
    # Việt Nam
    VietnamWorksCrawler,
    # Hàn Quốc
    SaraminCrawler,
    # Nước ngoài
    ArbeitnowCrawler, RemotiveCrawler, RemoteOKCrawler, JobicyCrawler, HimalayasCrawler,
    JobTechCrawler, MyCareersFutureCrawler, HNHiringCrawler,
)}
