import '../core/constants/api_endpoints.dart';
import '../core/network/api_client.dart';

/// 举报接口（docs/04 §8）：提交走 `POST /items/{item_id}/reports`。
///
/// 后端限制（由 `report_service.submit_report` 保证）：
/// 只能举报公开可见的信息、不能举报自己的、同一人对同一信息只能举报一次。
class ReportService {
  ReportService({ApiClient? client}) : _client = client ?? ApiClient.instance;

  final ApiClient _client;

  /// 举报理由（与后端 `ReportReason` 保持一致）。
  static const Map<String, String> reasons = <String, String>{
    'FAKE': '虚假信息',
    'PROHIBITED': '违规内容',
    'AD': '广告营销',
    'OTHER': '其他',
  };

  /// 提交举报；[description] 为选填说明（后端上限 500 字）。
  Future<void> submitReport(
    int itemId,
    String reason, {
    String? description,
  }) async {
    final String note = (description ?? '').trim();
    await _client.post<void>(
      ApiEndpoints.itemReports(itemId),
      data: <String, dynamic>{
        'reason': reason,
        if (note.isNotEmpty) 'description': note,
      },
    );
  }
}
