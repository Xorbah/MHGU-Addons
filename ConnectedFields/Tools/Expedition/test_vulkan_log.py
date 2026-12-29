import unittest
from check_vulkan_log import audit

SWAP='[vk] swapchain 768x432, 3 images'
STALE='[vk] acquire failed: -1000001004'
SHOT='[vk] saved shots/Entrance.png (768x432)'


def log(*lines):
    return audit(f'[09:00:{index:02d}.000] {s}' for index,s in enumerate(lines))


class VulkanLogTests(unittest.TestCase):
    def test_lost_device_is_distinct_even_with_a_previous_rebuild(self):
        r=log(SWAP,STALE,SWAP,SHOT,'FATAL: vkQueueSubmit(g_vk.queue, 1, &si, fence) failed: -4 (exec.c:272)')
        self.assertEqual(r['status'],'device_lost')
        self.assertEqual(r['device_lost'],['09:00:04.000'])

    def test_restore_needs_a_new_swapchain_and_a_later_capture(self):
        r=log(SWAP,SHOT,STALE,STALE,SWAP,SHOT,'[exit] code 0')
        self.assertEqual(r['status'],'rebuilt_with_capture')
        self.assertEqual(r['out_of_date'],[dict(first='09:00:02.000',last='09:00:03.000',
             count=2,new_swapchain='09:00:04.000',next_capture='09:00:05.000')])
        self.assertEqual(r['exit_code'],0)
        self.assertEqual(log(SWAP,SHOT,STALE,SWAP)['status'],'rebuilt_capture_unverified')
        self.assertEqual(log(SWAP,STALE,SWAP,SHOT,STALE)['status'],'out_of_date_no_rebuild_observed')

    def test_incomplete_and_unrelated_logs(self):
        self.assertEqual(log('[io] failed: -4')['status'],'no_swapchain_observed')
        self.assertEqual(log(SWAP,'[vk] acquire failed: -123')['status'],'other_vulkan_failure')
        self.assertEqual(log(SWAP,SHOT,'[exit] code 0')['status'],'no_recorded_error')
        self.assertIsNone(log(SWAP,SHOT)['exit_code'])
