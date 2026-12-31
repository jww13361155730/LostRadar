import 'dart:io';

import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/constants/api_endpoints.dart';
import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/network/api_exception.dart';
import '../../core/routes/app_routes.dart';
import '../../core/utils/date_utils.dart';
import '../../models/category.dart';
import '../../models/item.dart';
import '../../providers/auth_provider.dart';
import '../../services/category_service.dart';
import '../../services/item_service.dart';
import '../../widgets/app_snackbar.dart';
import '../../widgets/error_view.dart';
import '../../widgets/item_cover.dart';
import '../../widgets/loading_view.dart';

/// 发布 / 编辑信息（docs/05 §4 #9、#10）。
class ItemFormPage extends StatefulWidget {
  const ItemFormPage({super.key, this.itemId});

  /// 为空表示发布，非空表示编辑该信息。
  final int? itemId;

  @override
  State<ItemFormPage> createState() => _ItemFormPageState();
}

class _ItemFormPageState extends State<ItemFormPage> {
  static const int _maxImages = 5;
  static const int _maxImageBytes = 5 * 1024 * 1024;

  final ItemService _itemService = ItemService();
  final CategoryService _categoryService = CategoryService();
  final ImagePicker _imagePicker = ImagePicker();

  final GlobalKey<FormState> _formKey = GlobalKey<FormState>();
  final TextEditingController _titleController = TextEditingController();
  final TextEditingController _descriptionController = TextEditingController();
  final TextEditingController _locationController = TextEditingController();
  final TextEditingController _contactController = TextEditingController();

  bool get _isEdit => widget.itemId != null;

  String _itemType = 'LOST';
  int? _categoryId;
  DateTime _eventTime = DateTime.now();
  List<Category> _categories = const <Category>[];
  final List<ItemImage> _existingImages = <ItemImage>[];
  final List<String> _newImagePaths = <String>[];

  bool _isLoading = false;
  bool _submitting = false;
  String? _loadError;

  /// 新建模式下"创建成功但图片上传失败"时记住的 itemId。
  /// 再次点击提交时只做更新 + 重试上传，避免重复创建同一条物品。
  int? _createdItemId;

  @override
  void initState() {
    super.initState();
    _initialize();
  }

  @override
  void dispose() {
    _titleController.dispose();
    _descriptionController.dispose();
    _locationController.dispose();
    _contactController.dispose();
    super.dispose();
  }

  Future<void> _initialize() async {
    await _loadCategories();
    if (_isEdit) {
      await _loadDetail();
    }
  }

  Future<void> _loadCategories() async {
    try {
      final List<Category> categories = await _categoryService.listCategories();
      if (!mounted) {
        return;
      }
      setState(() {
        _categories = categories;
        _categoryId ??= categories.isNotEmpty ? categories.first.id : null;
      });
    } on ApiException catch (exception) {
      if (mounted) {
        setState(() => _loadError = exception.friendlyMessage);
      }
    }
  }

  Future<void> _loadDetail() async {
    setState(() {
      _isLoading = true;
      _loadError = null;
    });
    try {
      final ItemDetail detail = await _itemService.fetchDetail(widget.itemId!);
      if (!mounted) {
        return;
      }
      setState(() {
        _itemType = detail.itemType;
        _titleController.text = detail.title;
        _descriptionController.text = detail.description;
        _locationController.text = detail.location;
        _contactController.text = detail.contact;
        _eventTime = detail.eventTime;
        _categoryId = detail.category.id;
        _existingImages
          ..clear()
          ..addAll(detail.images);
        _isLoading = false;
      });
    } on ApiException catch (exception) {
      if (!mounted) {
        return;
      }
      setState(() {
        _loadError = exception.friendlyMessage;
        _isLoading = false;
      });
    }
  }

  Future<void> _pickImages() async {
    final int remaining = _maxImages - _existingImages.length - _newImagePaths.length;
    if (remaining <= 0) {
      AppSnackbar.show(context, '最多上传 $_maxImages 张图片');
      return;
    }
    final List<XFile> picked = await _imagePicker.pickMultiImage(limit: remaining);
    if (picked.isEmpty || !mounted) {
      return;
    }
    for (final XFile file in picked) {
      if (_newImagePaths.length >= remaining) {
        break;
      }
      final int size = await file.length();
      if (!mounted) {
        return;
      }
      if (size > _maxImageBytes) {
        AppSnackbar.show(context, '单张图片不能超过 5MB：${file.name}');
        continue;
      }
      _newImagePaths.add(file.path);
    }
    if (mounted) {
      setState(() {});
    }
  }

  Future<void> _removeExistingImage(ItemImage image) async {
    setState(() => _submitting = true);
    try {
      final List<ItemImage> remaining =
          await _itemService.deleteImage(widget.itemId!, image.id);
      if (!mounted) {
        return;
      }
      setState(() {
        _existingImages
          ..clear()
          ..addAll(remaining);
      });
      AppSnackbar.success(context, '图片已删除');
    } on ApiException catch (exception) {
      if (mounted) {
        AppSnackbar.error(context, exception.friendlyMessage);
      }
    } finally {
      if (mounted) {
        setState(() => _submitting = false);
      }
    }
  }

  Future<void> _pickEventTime() async {
    final DateTime now = DateTime.now();
    final DateTime? date = await showDatePicker(
      context: context,
      initialDate: _eventTime,
      firstDate: now.subtract(const Duration(days: 365 * 5)),
      lastDate: now,
      helpText: '选择事件日期',
    );
    if (date == null || !mounted) {
      return;
    }
    final TimeOfDay? time = await showTimePicker(
      context: context,
      initialTime: TimeOfDay.fromDateTime(_eventTime),
      helpText: '选择事件时间',
    );
    if (!mounted) {
      return;
    }
    final TimeOfDay finalTime = time ?? TimeOfDay.fromDateTime(_eventTime);
    setState(() {
      _eventTime = DateTime(date.year, date.month, date.day, finalTime.hour, finalTime.minute);
    });
  }

  Future<void> _submit() async {
    if (!(_formKey.currentState?.validate() ?? false)) {
      return;
    }
    if (_categoryId == null) {
      AppSnackbar.show(context, '请选择分类');
      return;
    }
    if (!context.read<AuthProvider>().isLoggedIn) {
      AppSnackbar.show(context, '请先登录');
      Navigator.of(context).pushNamed(AppRoutes.login);
      return;
    }

    setState(() => _submitting = true);
    try {
      // 编辑模式用 widget.itemId；新建模式若上次已创建成功（只是图片没传上去），
      // 则复用该 id 走更新，绝不重复调用 createItem。
      final int? existingId = _isEdit ? widget.itemId : _createdItemId;
      late final int itemId;
      if (existingId != null) {
        itemId = existingId;
        await _itemService.updateItem(
          itemId: itemId,
          itemType: _itemType,
          title: _titleController.text.trim(),
          description: _descriptionController.text.trim(),
          categoryId: _categoryId!,
          location: _locationController.text.trim(),
          eventTime: _eventTime,
          contact: _contactController.text.trim(),
        );
      } else {
        final ItemSummary created = await _itemService.createItem(
          itemType: _itemType,
          title: _titleController.text.trim(),
          description: _descriptionController.text.trim(),
          categoryId: _categoryId!,
          location: _locationController.text.trim(),
          eventTime: _eventTime,
          contact: _contactController.text.trim(),
        );
        itemId = created.id;
        _createdItemId = itemId;
      }

      String? uploadWarning;
      if (_newImagePaths.isNotEmpty) {
        try {
          await _itemService.uploadImages(itemId, List<String>.of(_newImagePaths));
          // 上传成功后清空待传列表，避免重复点击时把同一批图片再传一遍
          _newImagePaths.clear();
        } on ApiException catch (exception) {
          uploadWarning = exception.friendlyMessage;
        } catch (error) {
          // 本地图片读取失败（例如系统已清理了临时文件）也要给明确提示，不能静默卡住
          debugPrint('图片上传前读取本地文件失败：$error');
          uploadWarning = '所选图片已失效，请重新选择图片后再试';
        }
      }

      if (!mounted) {
        return;
      }
      if (uploadWarning != null) {
        // 物品已经创建/保存成功，只是图片没传上去：停在当前页，允许重试，
        // 并说明物品其实已经存在，避免用户以为发布失败而重复发布。
        AppSnackbar.show(
          context,
          '${_isEdit ? '信息已保存' : '信息已创建（待审核）'}，但图片上传失败：$uploadWarning。'
          '可再次点击下方按钮重试上传，或到「我的发布」编辑该信息补图',
        );
        return;
      }
      _createdItemId = null;
      if (_isEdit) {
        AppSnackbar.success(context, '已保存，信息将重新审核');
        Navigator.of(context).pop(true);
      } else {
        AppSnackbar.success(context, '发布成功，等待管理员审核');
        Navigator.of(context).pushReplacementNamed(
          AppRoutes.itemDetail,
          arguments: <String, dynamic>{'itemId': itemId},
        );
      }
    } on ApiException catch (exception) {
      if (mounted) {
        AppSnackbar.error(context, exception.friendlyMessage);
      }
    } finally {
      if (mounted) {
        setState(() => _submitting = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(_isEdit ? '编辑信息' : '发布信息')),
      body: _buildBody(),
      bottomNavigationBar: _loadError != null || _isLoading ? null : _bottomBar(),
    );
  }

  Widget _buildBody() {
    if (_isLoading) {
      return const LoadingView();
    }
    if (_loadError != null) {
      return ErrorView(message: _loadError!, onRetry: _initialize);
    }

    return Form(
      key: _formKey,
      child: ListView(
        padding: const EdgeInsets.all(AppSizes.pagePadding),
        children: <Widget>[
          Text('信息类型', style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: AppSizes.spacing8),
          Row(
            children: <Widget>[
              ChoiceChip(
                label: const Text('寻物启事'),
                selected: _itemType == 'LOST',
                onSelected: (_) => setState(() => _itemType = 'LOST'),
              ),
              const SizedBox(width: AppSizes.spacing8),
              ChoiceChip(
                label: const Text('招领信息'),
                selected: _itemType == 'FOUND',
                onSelected: (_) => setState(() => _itemType = 'FOUND'),
              ),
            ],
          ),
          const SizedBox(height: AppSizes.spacing16),
          TextFormField(
            controller: _titleController,
            textInputAction: TextInputAction.next,
            maxLength: 50,
            decoration: const InputDecoration(labelText: '标题', counterText: ''),
            validator: (String? value) {
              final String text = value?.trim() ?? '';
              if (text.length < 2) {
                return '标题至少 2 个字';
              }
              return null;
            },
          ),
          const SizedBox(height: AppSizes.spacing12),
          DropdownButtonFormField<int>(
            initialValue: _categoryId,
            isExpanded: true,
            decoration: const InputDecoration(labelText: '分类'),
            items: _categories
                .map(
                  (Category category) => DropdownMenuItem<int>(
                    value: category.id,
                    child: Text(category.name),
                  ),
                )
                .toList(),
            onChanged: (int? value) => setState(() => _categoryId = value),
            validator: (int? value) => value == null ? '请选择分类' : null,
          ),
          const SizedBox(height: AppSizes.spacing12),
          TextFormField(
            controller: _locationController,
            textInputAction: TextInputAction.next,
            maxLength: 150,
            decoration: const InputDecoration(labelText: '地点', counterText: ''),
            validator: (String? value) {
              if ((value ?? '').trim().isEmpty) {
                return '请填写地点';
              }
              return null;
            },
          ),
          const SizedBox(height: AppSizes.spacing12),
          InkWell(
            onTap: _pickEventTime,
            child: InputDecorator(
              decoration: const InputDecoration(labelText: '事件时间'),
              child: Row(
                children: <Widget>[
                  Expanded(child: Text(AppDateUtils.formatDateTime(_eventTime))),
                  const Icon(Icons.calendar_today_outlined, size: 18),
                ],
              ),
            ),
          ),
          const SizedBox(height: AppSizes.spacing12),
          TextFormField(
            controller: _descriptionController,
            maxLines: 5,
            maxLength: 1000,
            decoration: const InputDecoration(
              labelText: '物品描述',
              alignLabelWithHint: true,
              hintText: '品牌、颜色、特征、丢失/捡到的经过等',
            ),
            validator: (String? value) {
              final String text = value?.trim() ?? '';
              if (text.length < 10) {
                return '描述至少 10 个字';
              }
              return null;
            },
          ),
          const SizedBox(height: AppSizes.spacing12),
          TextFormField(
            controller: _contactController,
            maxLength: 120,
            decoration: const InputDecoration(
              labelText: '联系方式',
              hintText: '微信 / QQ / 手机号，仅认领流程中使用',
              counterText: '',
            ),
            validator: (String? value) {
              if ((value ?? '').trim().isEmpty) {
                return '请填写联系方式';
              }
              return null;
            },
          ),
          const SizedBox(height: AppSizes.spacing24),
          Row(
            children: <Widget>[
              Text('图片', style: Theme.of(context).textTheme.titleMedium),
              const SizedBox(width: AppSizes.spacing8),
              Text(
                '${_existingImages.length + _newImagePaths.length}/$_maxImages',
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ],
          ),
          const SizedBox(height: AppSizes.spacing8),
          Wrap(
            spacing: AppSizes.spacing8,
            runSpacing: AppSizes.spacing8,
            children: <Widget>[
              ..._existingImages.map(_existingImageTile),
              ..._newImagePaths.map(_newImageTile),
              if (_existingImages.length + _newImagePaths.length < _maxImages)
                InkWell(
                  onTap: _pickImages,
                  child: Container(
                    width: 72,
                    height: 72,
                    decoration: BoxDecoration(
                      color: AppColors.neutralLight,
                      borderRadius: BorderRadius.circular(AppSizes.radiusButton),
                    ),
                    child: const Icon(Icons.add_a_photo_outlined, color: AppColors.textSecondary),
                  ),
                ),
            ],
          ),
          const SizedBox(height: AppSizes.spacing24),
        ],
      ),
    );
  }

  Widget _existingImageTile(ItemImage image) {
    return Stack(
      children: <Widget>[
        ItemCover(
          imageUrl: ApiEndpoints.resolveMediaUrl(image.filePath),
          size: 72,
          borderRadius: BorderRadius.circular(AppSizes.radiusButton),
        ),
        Positioned(
          top: 0,
          right: 0,
          child: InkWell(
            onTap: _submitting ? null : () => _removeExistingImage(image),
            child: Container(
              padding: const EdgeInsets.all(2),
              decoration: const BoxDecoration(
                color: AppColors.textPrimary,
                shape: BoxShape.circle,
              ),
              child: const Icon(Icons.close, size: 12, color: Colors.white),
            ),
          ),
        ),
      ],
    );
  }

  Widget _newImageTile(String path) {
    return Stack(
      children: <Widget>[
        ClipRRect(
          borderRadius: BorderRadius.circular(AppSizes.radiusButton),
          child: Image.file(File(path), width: 72, height: 72, fit: BoxFit.cover),
        ),
        Positioned(
          top: 0,
          right: 0,
          child: InkWell(
            onTap: () => setState(() => _newImagePaths.remove(path)),
            child: Container(
              padding: const EdgeInsets.all(2),
              decoration: const BoxDecoration(
                color: AppColors.textPrimary,
                shape: BoxShape.circle,
              ),
              child: const Icon(Icons.close, size: 12, color: Colors.white),
            ),
          ),
        ),
      ],
    );
  }

  Widget _bottomBar() {
    return SafeArea(
      child: Container(
        padding: const EdgeInsets.all(AppSizes.pagePadding),
        decoration: const BoxDecoration(
          color: AppColors.surface,
          border: Border(top: BorderSide(color: AppColors.border, width: 0.5)),
        ),
        child: ElevatedButton(
          onPressed: _submitting ? null : _submit,
          child: _submitting
              ? const SizedBox(
                  width: 20,
                  height: 20,
                  child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                )
              : Text(_isEdit ? '保存修改' : '提交发布'),
        ),
      ),
    );
  }
}
