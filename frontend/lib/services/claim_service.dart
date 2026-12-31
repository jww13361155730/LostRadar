import '../core/constants/api_endpoints.dart';
import '../core/network/api_client.dart';
import '../core/network/json_parser.dart';
import '../models/claim.dart';
import '../models/page_result.dart';

/// 认领接口（docs/04 §6）。
class ClaimService {
  ClaimService({ApiClient? client}) : _client = client ?? ApiClient.instance;

  final ApiClient _client;

  Future<Claim> submit(
    int itemId, {
    required String message,
    required String verificationInfo,
  }) async {
    final Map<String, dynamic> data = await _client.post<Map<String, dynamic>>(
      ApiEndpoints.itemClaims(itemId),
      data: <String, dynamic>{
        'message': message,
        'verification_info': verificationInfo,
      },
      parser: asJsonMap,
    );
    return Claim.fromJson(data);
  }

  /// 我提交的认领申请（可含 `CANCELLED`）。
  Future<PageResult<Claim>> listMyClaims({
    String? status,
    int page = 1,
    int pageSize = 10,
  }) async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.myClaims,
      query: <String, dynamic>{
        'page': page,
        'page_size': pageSize,
        'status': ?status,
      },
      parser: asJsonMap,
    );
    return PageResult<Claim>.fromJson(data, itemParser: Claim.fromJson);
  }

  /// 我收到的认领申请（我是发布者）。
  Future<PageResult<Claim>> listReceivedClaims({
    String? status,
    int? itemId,
    int page = 1,
    int pageSize = 10,
  }) async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.myReceivedClaims,
      query: <String, dynamic>{
        'page': page,
        'page_size': pageSize,
        'status': ?status,
        'item_id': ?itemId,
      },
      parser: asJsonMap,
    );
    return PageResult<Claim>.fromJson(data, itemParser: Claim.fromJson);
  }

  Future<Claim> approve(int claimId) async {
    final Map<String, dynamic> data = await _client.post<Map<String, dynamic>>(
      ApiEndpoints.claimApprove(claimId),
      parser: asJsonMap,
    );
    return Claim.fromJson(data);
  }

  Future<Claim> reject(int claimId, {required String reason}) async {
    final Map<String, dynamic> data = await _client.post<Map<String, dynamic>>(
      ApiEndpoints.claimReject(claimId),
      data: <String, dynamic>{'reason': reason},
      parser: asJsonMap,
    );
    return Claim.fromJson(data);
  }

  Future<Claim> withdraw(int claimId) async {
    final Map<String, dynamic> data = await _client.post<Map<String, dynamic>>(
      ApiEndpoints.claimWithdraw(claimId),
      parser: asJsonMap,
    );
    return Claim.fromJson(data);
  }

  Future<Claim> complete(int claimId) async {
    final Map<String, dynamic> data = await _client.post<Map<String, dynamic>>(
      ApiEndpoints.claimComplete(claimId),
      parser: asJsonMap,
    );
    return Claim.fromJson(data);
  }
}
